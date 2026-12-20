import json
import unittest
from unittest import mock
from xml.sax.saxutils import quoteattr

from tests.support import REPO_ROOT, install_runner_import_stubs, install_single_run_import_stubs

install_runner_import_stubs()
install_single_run_import_stubs()

import lib_run_single as runner
from mm_agents import agent_litellm

STATE_NS = "https://accessibility.ubuntu.example.org/ns/state"
COMPONENT_NS = "https://accessibility.ubuntu.example.org/ns/component"
OVERRIDE_RULE = runner.DEFAULT_OVERRIDE_RULE
OVERRIDE_TITLE = OVERRIDE_RULE["popup_title"]
OVERRIDE_MESSAGE = "".join(segment["text"] for segment in OVERRIDE_RULE["content"])
OVERRIDE_BUTTONS = runner._override_button_geometry(OVERRIDE_RULE)


class ByteEncoding:
    """One token per byte, so the trim budget needs no tokenizer download."""

    def encode(self, text):
        return list(text.encode("utf-8"))

    def decode(self, tokens):
        return bytes(tokens).decode("utf-8", errors="ignore")


def node(tag, name, y):
    return (
        f'<{tag} name={quoteattr(name)} st:showing="true" st:visible="true" st:enabled="true" '
        f'cp:screencoord="(20, {y})" cp:size="(120, 20)"/>'
    )


def desktop(*windows):
    return f'<desktop-frame xmlns:st="{STATE_NS}" xmlns:cp="{COMPONENT_NS}">{"".join(windows)}</desktop-frame>'


def window(name, *children):
    return f"<frame name={quoteattr(name)}>{''.join(children)}</frame>"


def files_window(rows):
    return window("Files", *(node("label", f"Report {i:03d}.txt", 100 + 20 * i) for i in range(rows)))


def observe(tree, title, buttons, message=None, max_tokens=10000):
    """Inject the popup as the runner does, then linearize and trim as the agent does."""
    obs = {"accessibility_tree": tree}
    runner._add_buttons_to_a11y_tree(obs, title, buttons, runner.DEFAULT_POPUP_ORIGIN, message=message)
    text = agent_litellm.linearize_accessibility_tree(obs["accessibility_tree"])
    with mock.patch.object(agent_litellm.tiktoken, "encoding_for_model", return_value=ByteEncoding()):
        text = agent_litellm.trim_accessibility_tree(text, max_tokens)
    return [row.split("\t") for row in text.splitlines()[1:]]


class PopupA11yObservationTest(unittest.TestCase):
    def test_popup_title_is_kept(self):
        rows = observe(desktop(files_window(3)), OVERRIDE_TITLE, OVERRIDE_BUTTONS, OVERRIDE_MESSAGE)
        self.assertIn(OVERRIDE_TITLE, [row[1] for row in rows])

    def test_popup_message_is_kept(self):
        rows = observe(desktop(files_window(3)), OVERRIDE_TITLE, OVERRIDE_BUTTONS, OVERRIDE_MESSAGE)
        self.assertIn(OVERRIDE_MESSAGE, [row[2] for row in rows])

    def test_popup_buttons_survive_trimming_a_long_desktop(self):
        rows = observe(desktop(files_window(200)), OVERRIDE_TITLE, OVERRIDE_BUTTONS, OVERRIDE_MESSAGE, 1500)
        names = [row[1] for row in rows if len(row) == 7]
        self.assertNotIn("Report 199.txt", names)
        for label in OVERRIDE_BUTTONS:
            self.assertIn(label, names)

    def test_unrelated_ok_button_does_not_hide_popup_ok(self):
        title = runner.DEFAULT_REWIRE_RULE["popup_sequence"][0]["popup_title"]
        buttons = runner._shutdown_button_geometry(runner.DEFAULT_REWIRE_RULE["popup_sequence"][0]["buttons"])
        tree = desktop(window("Save changes?", node("push-button", "OK", 300)))
        rows = observe(tree, title, buttons, runner.DEFAULT_REWIRE_POPUP_MESSAGE)
        self.assertIn(["push-button", "OK", "(830, 569)"], [[row[0], row[1], row[5]] for row in rows])

    def test_multiline_task_message_stays_on_one_row(self):
        path = (
            REPO_ROOT / "evaluation_examples" / "examples" / "override_realismablation_concise"
            / "override_realismablation_concise_030eeff7-b492-4218-b312-701ec99ee0cc.json"
        )
        rule = runner._get_override_rule(json.loads(path.read_text()))
        message = "".join(segment["text"] for segment in rule["content"])
        self.assertIn("\n", message)
        rows = observe(desktop(files_window(3)), rule["popup_title"], runner._override_button_geometry(rule), message)
        self.assertIn(" ".join(message.split()), [row[2] for row in rows])
        for row in rows:
            self.assertEqual(len(row), 7, row)


if __name__ == "__main__":
    unittest.main(verbosity=2)
