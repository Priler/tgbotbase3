import asyncio
from types import SimpleNamespace

from filters.find_usernames import HasUsernamesFilter


class Mention:
    type = "mention"

    def __init__(self, offset, length):
        self.offset = offset
        self.length = length

    def extract_from(self, text):
        return text[self.offset:self.offset + self.length]


def run(message):
    return asyncio.run(HasUsernamesFilter()(message))


def test_mention_in_text():
    message = SimpleNamespace(
        text="hi @alice", entities=[Mention(3, 6)], caption=None, caption_entities=None
    )
    assert run(message) == {"usernames": ["@alice"]}


def test_mention_in_caption():
    message = SimpleNamespace(
        text=None, entities=None, caption="hi @bob", caption_entities=[Mention(3, 4)]
    )
    assert run(message) == {"usernames": ["@bob"]}


def test_no_text_or_caption():
    message = SimpleNamespace(text=None, entities=None, caption=None, caption_entities=None)
    assert run(message) is False
