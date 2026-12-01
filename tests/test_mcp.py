import json
import unittest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from backend.higgsfield_cli import build_higgsfield_command


class ThumbnailToolsTest(unittest.IsolatedAsyncioTestCase):
    async def test_server_lists_the_workflow_tools(self):
        server = StdioServerParameters(command=sys.executable, args=["mcp_server.py"],
                                      cwd=str(Path(__file__).resolve().parents[1]))
        async with stdio_client(server) as streams, ClientSession(*streams) as client:
            await client.initialize()
            names = {tool.name for tool in (await client.list_tools()).tools}
            self.assertEqual(names, {"analyze_channel_style", "generate_thumbnail",
                "iterate_generated_thumbnail", "get_current_style_profile", "list_thumbnail_generations"})
            result = await client.call_tool("list_thumbnail_generations", {"limit": 1})
            self.assertFalse(result.isError)
            self.assertIsInstance(json.loads(result.content[0].text), list)

    def test_higgsfield_job_uses_selected_references(self):
        with TemporaryDirectory() as folder:
            image = Path(folder) / "demo.png"
            image.touch()
            command = build_higgsfield_command("A greenhouse at dawn", [str(image)], wait=False)
            self.assertIn(str(image), command)
            self.assertIn("16:9", command)
            self.assertNotIn("--wait", command)
