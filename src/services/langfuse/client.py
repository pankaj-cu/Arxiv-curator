"""Langfuse v3 adapter for request spans, generations, and LangGraph callbacks."""
import logging
from contextlib import contextmanager

from langfuse import Langfuse
from src.config import Settings

logger = logging.getLogger(__name__)


class LangfuseTracer:
    def __init__(self, settings: Settings):
        self.settings = settings.langfuse
        self.client = None
        if self.settings.enabled and self.settings.public_key and self.settings.secret_key:
            self.client = Langfuse(
                public_key=self.settings.public_key,
                secret_key=self.settings.secret_key,
                host=self.settings.host,
                flush_at=self.settings.flush_at,
                flush_interval=self.settings.flush_interval,
            )

    @contextmanager
    def trace_rag_request(self, query, user_id=None, session_id=None, metadata=None):
        if not self.client:
            yield None
            return
        # Do not catch errors raised by the request body and yield a second time.
        with self.client.start_as_current_span(name="rag_request", input={"query": query}, metadata=metadata) as span:
            span.update_trace(user_id=user_id, session_id=session_id)
            yield span

    def create_span(self, trace, name, input_data=None, metadata=None):
        if not self.client or trace is None:
            return None
        return trace.start_span(name=name, input=input_data, metadata=metadata)

    def update_span(self, span, output=None, metadata=None, level=None, status_message=None):
        if span is not None:
            values = {"output": output, "metadata": metadata, "level": level, "status_message": status_message}
            span.update(**{key: value for key, value in values.items() if value is not None})

    def end_span(self, span, output=None, metadata=None):
        self.update_span(span, output=output, metadata=metadata)
        if span is not None:
            span.end()

    def get_trace_id(self, trace=None):
        if trace is not None:
            return trace.trace_id
        return self.client.get_current_trace_id() if self.client else None

    def get_callback_handler(self, **kwargs):
        if self.client:
            from langfuse.langchain import CallbackHandler
            return CallbackHandler(public_key=self.settings.public_key)
        return None

    def submit_feedback(self, trace_id, score, name="user-feedback", comment=None):
        if not self.client:
            return False
        self.client.create_score(trace_id=trace_id, name=name, value=score, comment=comment)
        return True

    def flush(self):
        if self.client:
            self.client.flush()

    def shutdown(self):
        if self.client:
            self.client.shutdown()
