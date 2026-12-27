"""Diagrammatica's functions are methods of classes that expect an agent framework, Orchestral. Nothing here talks to a model,
so these few lines stand in for the framework: a tool is an object with its arguments as attributes."""
import json


class BaseTool:
    def __init__(self, **fields):
        self.__dict__.update(fields)

    def execute(self, **fields):
        self.__dict__.update(fields)
        return self._run()

    def format_error(self, **what):
        return json.dumps({"status": "error", **what})
