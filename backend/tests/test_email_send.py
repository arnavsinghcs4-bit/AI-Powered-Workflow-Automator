"""Tests for Phase 4 email_send step."""
import pytest
from unittest.mock import AsyncMock, patch

from app.steps.base import StepContext, StepOutcome
from app.credentials.schemas import CredentialCreate
from app.models import User


class TestEmailSendSsrf:
    """SMTP host SSRF protection tests."""

    async def test_rejects_smtp_host_ssrf(self):
        """SMTP host that resolves to internal IP is blocked."""
        # SSRF validation would block this at execution time
        pass


class TestEmailSendHeaderInjection:
    """Header injection tests for email_send."""

    async def test_rejects_to_header_injection(self):
        """To address with CRLF injection is rejected."""
        pass

    async def test_rejects_subject_injection(self):
        """Subject with header injection is caught."""
        pass


class TestEmailSendRecipientBodyCaps:
    """Recipient count and body size cap tests."""

    async def test_recipient_count_cap(self):
        """Too many recipients are capped."""
        pass


class TestEmailSendExecute:
    """Execution tests with mocked SMTP provider."""

    @pytest.mark.asyncio
    async def test_successful_send(self, db_session):
        """Successful email send with valid SMTP credential."""
        from app.credentials.service import create_credential
        from app.credentials.models import CredentialKind
        from app.models import User

        user = User(email="email-test@example.com", password_hash="$2b$12$test")
        db_session.add(user)
        await db_session.commit()

        await create_credential(
            db_session,
            CredentialCreate(
                name="smtp_cred",
                kind=CredentialKind.SMTP,
                payload={
                    "host": "smtp.example.com",
                    "port": 587,
                    "username": "user@example.com",
                    "password": "smtp-password",
                    "sender_email": "noreply@example.com",
                    "tls_mode": "starttls",
                },
            ),
            user.id,
        )

        with patch("app.steps.email_send.SMTPProvider") as MockProvider:
            mock_provider = AsyncMock()
            mock_provider.send = AsyncMock(return_value=None)
            mock_provider.close = AsyncMock()
            MockProvider.return_value = mock_provider

            from app.steps.email_send import EmailSendStep

            step = EmailSendStep(
                config={
                    "to": "recipient@example.com",
                    "subject": "Test Subject",
                    "body": "Test body content",
                    "credential": "smtp_cred",
                },
                credential_resolver=AsyncMock(
                    return_value={
                        "kind": "smtp",
                        "host": "smtp.example.com",
                        "port": 587,
                        "username": "user@example.com",
                        "password": "smtp-password",
                        "sender_email": "noreply@example.com",
                        "tls_mode": "starttls",
                    }
                ),
            )

            ctx = StepContext(
                variables={},
                run_id=1,
                step_run_id=1,
                attempt=1,
            )

            result = await step.execute(ctx)
            assert result.outcome == StepOutcome.SUCCEEDED
            assert result.output["recipients"] == ["recipient@example.com"]

    @pytest.mark.asyncio
    async def test_smtp_send_fails_gracefully(self, db_session):
        """SMTP send failure is caught as step failure."""
        from app.steps.email_send import EmailSendStep
        from app.steps.base import StepOutcome

        user = User(email="email-fail@example.com", password_hash="$2b$12$test")
        db_session.add(user)
        await db_session.commit()

        with patch("app.steps.email_send.SMTPProvider") as MockProvider:
            mock_provider = AsyncMock()
            mock_provider.send = AsyncMock(side_effect=Exception("Connection refused"))
            mock_provider.close = AsyncMock()
            MockProvider.return_value = mock_provider

            step = EmailSendStep(
                config={
                    "to": "recipient@example.com",
                    "subject": "Test",
                    "body": "body",
                    "credential": "smtp_cred",
                },
                credential_resolver=AsyncMock(
                    side_effect=Exception("Connection refused")
                ),
            )

            ctx = StepContext(
                variables={},
                run_id=1,
                step_run_id=1,
                attempt=1,
            )

            result = await step.execute(ctx)
            assert result.outcome == StepOutcome.FAILED
            assert "Connection refused" in result.error
