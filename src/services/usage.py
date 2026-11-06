"""Record model calls across agent nodes without treating missing usage as zero."""

from langchain_core.callbacks import BaseCallbackHandler


class UsageRecorder(BaseCallbackHandler):
    def __init__(self):
        self.calls = []

    def on_llm_end(self, response, **kwargs):
        usage = None
        for batch in response.generations:
            for generation in batch:
                usage = getattr(getattr(generation, "message", None), "usage_metadata", None)
                if usage:
                    break
        self.calls.append(dict(usage) if usage else None)

    def on_llm_error(self, error, **kwargs):
        self.calls.append(None)

    def summary(self):
        known = [c for c in self.calls if c is not None]
        return {
            "calls": len(self.calls),
            "unknown_calls": len(self.calls) - len(known),
            "input_tokens": sum(c.get("input_tokens", 0) for c in known),
            "output_tokens": sum(c.get("output_tokens", 0) for c in known),
            "complete": len(known) == len(self.calls) and bool(self.calls),
        }
