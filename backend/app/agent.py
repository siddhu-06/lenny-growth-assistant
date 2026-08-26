import asyncio
import json
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

from app.config import Settings
from app.errors import AppError
from app.logging import logger


@dataclass(slots=True)
class AgentResult:
    text: str
    latency_ms: int
    usage: dict


class PiAgentGateway:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def validate_configuration(self) -> None:
        provider = self.settings.llm_provider
        if provider == "anthropic" and not self.settings.anthropic_api_key:
            raise AppError(
                "model_configuration_error",
                "Anthropic is selected but ANTHROPIC_API_KEY is not configured.",
                status_code=503,
            )
        if provider == "openai" and not self.settings.openai_api_key:
            raise AppError(
                "model_configuration_error",
                "OpenAI is selected but OPENAI_API_KEY is not configured.",
                status_code=503,
            )
        if not shutil.which(self.settings.pi_command):
            raise AppError(
                "agent_unavailable",
                "Pi Coding Agent is not installed or PI_COMMAND is incorrect.",
                status_code=503,
                retryable=False,
            )

    async def generate(self, prompt: str, *, request_id: str, session_id: str) -> AgentResult:
        self.validate_configuration()
        started = time.perf_counter()
        command = [
            self.settings.pi_command,
            "--mode",
            "rpc",
            "--no-session",
            "--provider",
            self.settings.llm_provider,
            "--model",
            self.settings.effective_model,
        ]
        if self.settings.llm_provider == "ollama":
            command.extend(["--api-key", "ollama"])

        env = os.environ.copy()
        if self.settings.anthropic_api_key:
            env["ANTHROPIC_API_KEY"] = self.settings.anthropic_api_key
        if self.settings.openai_api_key:
            env["OPENAI_API_KEY"] = self.settings.openai_api_key

        working_dir = Path(os.getenv("PI_WORK_DIR", "/tmp/lenny-agent"))
        working_dir.mkdir(parents=True, exist_ok=True)
        logger.info(
            "pi_rpc_started",
            component="pi_rpc",
            request_id=request_id,
            session_id=session_id,
            provider=self.settings.llm_provider,
            model=self.settings.effective_model,
        )
        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=working_dir,
                env=env,
            )
        except OSError as error:
            raise AppError(
                "agent_unavailable",
                "Pi Coding Agent could not be started.",
                status_code=503,
                retryable=True,
                details={"reason": str(error)},
            ) from error

        stderr_task = asyncio.create_task(process.stderr.read()) if process.stderr else None
        payload = json.dumps({"id": request_id, "type": "prompt", "message": prompt}) + "\n"
        assert process.stdin is not None
        process.stdin.write(payload.encode("utf-8"))
        await process.stdin.drain()

        async def collect() -> tuple[str, dict]:
            assert process.stdout is not None
            pieces: list[str] = []
            usage: dict = {}
            while line := await process.stdout.readline():
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if event.get("type") == "response" and event.get("success") is False:
                    raise AppError(
                        "model_request_rejected",
                        event.get("error", "The model request was rejected."),
                        status_code=503,
                        retryable=False,
                    )
                if event.get("type") == "message_update":
                    delta = event.get("assistantMessageEvent", {})
                    if delta.get("type") == "text_delta":
                        pieces.append(delta.get("delta", ""))
                    usage = event.get("usage") or usage
                if event.get("type") == "agent_settled":
                    break
                if event.get("type") == "agent_end" and event.get("willRetry") is False:
                    # Older Pi versions may not emit agent_settled.
                    await asyncio.sleep(0)
            return "".join(pieces).strip(), usage

        try:
            text, usage = await asyncio.wait_for(
                collect(), timeout=self.settings.pi_timeout_seconds
            )
        except TimeoutError as error:
            process.kill()
            await process.wait()
            raise AppError(
                "model_timeout",
                "The selected model did not finish before the configured timeout.",
                status_code=504,
                retryable=True,
            ) from error
        finally:
            if process.returncode is None:
                process.terminate()
                try:
                    await asyncio.wait_for(process.wait(), timeout=3)
                except TimeoutError:
                    process.kill()
                    await process.wait()

        stderr = (await stderr_task).decode("utf-8", errors="replace") if stderr_task else ""
        if not text:
            raise AppError(
                "empty_model_response",
                "The selected model returned no answer.",
                status_code=502,
                retryable=True,
                details={"process_error": stderr[-500:] if stderr else None},
            )
        latency_ms = int((time.perf_counter() - started) * 1000)
        logger.info(
            "pi_rpc_completed",
            component="pi_rpc",
            request_id=request_id,
            session_id=session_id,
            provider=self.settings.llm_provider,
            model=self.settings.effective_model,
            latency_ms=latency_ms,
            output_chars=len(text),
        )
        return AgentResult(text=text, latency_ms=latency_ms, usage=usage)
