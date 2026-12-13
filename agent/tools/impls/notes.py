import json
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ..tool import Tool


@dataclass(frozen=True)
class NoteListArgs:
    pass


@dataclass(frozen=True)
class NoteArgs:
    id: str


class ListNotesTool(Tool[NoteListArgs]):
    name = "list_notes"
    description = "List the available notes and their ids, titles, and dates."

    def __init__(self, log, base_url):
        super().__init__(log)
        self.base_url = base_url

    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        }

    def run(self, args: NoteListArgs) -> dict:
        url = f"{self.base_url.rstrip('/')}/notes/index.json"
        try:
            request = Request(url, headers={"Accept": "application/json"})
            with urlopen(request, timeout=30) as response:
                data = json.load(response)
        except HTTPError as exc:
            if exc.code == 404:
                return {
                    "status": "no_data",
                    "message": "No notes index is available.",
                }
            raise RuntimeError(f"Notes endpoint returned HTTP {exc.code}") from None
        except URLError:
            raise RuntimeError("Could not reach the notes endpoint") from None

        return {
            "status": "ok",
            "notes": data.get("notes", []),
            "data": data,
        }

    @staticmethod
    def validate_args(args: dict) -> NoteListArgs:
        if not isinstance(args, dict) or set(args):
            raise ValueError("Tool arguments must be an empty object")
        return NoteListArgs()


class GetNoteTool(Tool[NoteArgs]):
    name = "get_note"
    description = "Read one complete note by its id."

    def __init__(self, log, base_url):
        super().__init__(log)
        self.base_url = base_url

    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "id": {
                    "type": "string",
                    "description": "The note id from list_notes.",
                }
            },
            "required": ["id"],
            "additionalProperties": False,
        }

    def run(self, args: NoteArgs) -> dict:
        url = f"{self.base_url.rstrip('/')}/notes/{args.id}.md"
        try:
            request = Request(url, headers={"Accept": "text/markdown"})
            with urlopen(request, timeout=30) as response:
                content = response.read().decode("utf-8")
        except HTTPError as exc:
            if exc.code == 404:
                return {
                    "status": "no_data",
                    "id": args.id,
                    "message": "No note is available for this id.",
                }
            raise RuntimeError(f"Notes endpoint returned HTTP {exc.code}") from None
        except URLError:
            raise RuntimeError("Could not reach the notes endpoint") from None

        return {
            "status": "ok",
            "id": args.id,
            "content": content,
            "markdown": content,
            "data": content,
        }

    @staticmethod
    def validate_args(args: dict) -> NoteArgs:
        if not isinstance(args, dict) or set(args) != {"id"}:
            raise ValueError("Tool arguments must contain exactly one field: id")
        note_id = args["id"]
        if not isinstance(note_id, str) or not note_id.strip():
            raise ValueError("id must not be empty")
        if note_id != note_id.strip() or "/" in note_id or "\\" in note_id:
            raise ValueError("id must be a note id, not a path")
        return NoteArgs(id=note_id)
