"""A stand-in for the Bedrock runtime client, for tests and the offline sample."""


class FakeBedrock:
    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.requests = []

    def converse(self, **kwargs):
        self.requests.append(kwargs)
        name = kwargs["toolConfig"]["tools"][0]["toolSpec"]["name"]
        return {"output": {"message": {"content": [{"toolUse": {"name": name, "toolUseId": "t1", "input": self.outputs.pop(0)}}]}},
                "usage": {"inputTokens": 100, "outputTokens": 50}}
