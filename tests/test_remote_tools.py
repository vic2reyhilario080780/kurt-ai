"""Device-pairing v2's REMOTE_TOOLS contract: the exact set a web-dispatched
action may call on the paired CLI (see kurt/capabilities/bridge.py)."""
import unittest

from kurt.capabilities.bridge import CHAT_TOOLS, NativeToolRouter


class RemoteToolsTests(unittest.TestCase):
    def test_includes_app_launch_and_sandboxed_shell_code_file_tools(self):
        expected = {
            "set_task_goal", "open_application", "open_browser_url",
            "bash", "run_code", "read_file", "list_dir", "find_files", "grep_search",
            "create_file", "edit_file",
        }
        self.assertEqual(NativeToolRouter.REMOTE_TOOLS, expected)

    def test_excludes_mcp_other_cli_and_ui_clicking_tools(self):
        excluded = {"mcp_tool", "mcp_list_servers", "mcp_list_tools", "delegate_cli",
                    "codex_task", "background_task", "click_element", "fill_field", "move_pointer"}
        self.assertEqual(NativeToolRouter.REMOTE_TOOLS & excluded, set())

    def test_every_remote_tool_name_is_a_real_declared_tool(self):
        declared = {tool["name"] for tool in CHAT_TOOLS}
        self.assertTrue(NativeToolRouter.REMOTE_TOOLS <= declared)


class HostedToolsTests(unittest.TestCase):
    def test_includes_skill_workflow_news_and_now_web_browsing(self):
        expected = {"list_skills", "load_skill", "search_native", "inspect_native", "world_news",
                    "search_web", "read_webpage"}
        self.assertEqual(NativeToolRouter.HOSTED_TOOLS, expected)

    def test_excludes_local_execution_and_mcp_tools(self):
        excluded = {"bash", "run_code", "read_file", "edit_file", "create_file",
                    "mcp_tool", "delegate_cli", "run_native"}
        self.assertEqual(NativeToolRouter.HOSTED_TOOLS & excluded, set())


if __name__ == "__main__":
    unittest.main()
