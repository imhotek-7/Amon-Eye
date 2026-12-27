"""Smoke tests for the Amon-Eye Flask server (no camera or browser required)."""

# Import base64 to build and decode frame chunks in tests.
import base64
# Import contextlib to capture terminal output in menu tests.
import contextlib
# Import importlib.util to load the hyphenated Amon-Eye.py file as a module.
import importlib.util
# Import io to capture printed menu text in tests.
import io
# Import os to inspect files written by the server.
import os
# Import shutil to check whether the openssl binary is available.
import shutil
# Import ssl to validate the generated certificate and key pair.
import ssl
# Import subprocess to build a TimeoutExpired exception in the ngrok timeout test.
import subprocess
# Import tempfile to isolate every test in its own capture folder.
import tempfile
# Import unittest to define standard test cases.
import unittest
# Import mock to fake keyboard input in terminal menu handlers.
from unittest import mock
# Import Path to locate the project root reliably.
from pathlib import Path

# Project root is the parent folder of the tests directory.
ROOT = Path(__file__).resolve().parents[1]
# Full path of the main server script.
MODULE_PATH = ROOT / "Amon-Eye.py"


# Load a fresh copy of Amon-Eye.py so each test starts with clean globals.
def load_module():
    # Build an importlib spec pointing at the Amon-Eye.py file.
    spec = importlib.util.spec_from_file_location("amon_eye", MODULE_PATH)
    # Create an empty module object from the spec.
    module = importlib.util.module_from_spec(spec)
    # Execute the file to populate the module.
    spec.loader.exec_module(module)
    # Return the loaded module.
    return module


# Group all smoke tests for the Flask routes and the three server modes.
class AmonEyeSmokeTests(unittest.TestCase):
    # Prepare a fresh module, a temporary capture folder and a test client.
    def setUp(self):
        # Load a fresh Amon-Eye module so state does not leak between tests.
        self.mod = load_module()
        # Create a temporary directory used as the capture folder.
        self.tmp = tempfile.TemporaryDirectory()
        # Point the module at the temporary capture folder.
        self.mod.CAPTURE_DIR = self.tmp.name
        # Start in image capture mode.
        self.mod.MODE = "images"
        # Reset the capture counter.
        self.mod.CAPTURE_COUNT = 0
        # Reset the latest live frame.
        self.mod.LIVE_FRAME = None
        # Reset the live frame version.
        self.mod.LIVE_ID = 0
        # Reset any active video recording.
        self.mod.VIDEO_FILE = None
        # Reset the video size counter.
        self.mod.VIDEO_SIZE = 0
        # Create a Flask test client for HTTP calls.
        self.client = self.mod.app.test_client()

    # Clean up the temporary capture folder after each test.
    def tearDown(self):
        # Remove the temporary directory and its contents.
        self.tmp.cleanup()

    # Check that "/" serves the camera page and "/api/mode" exposes the mode.
    def test_home_and_mode_endpoint(self):
        # Request the camera page.
        response = self.client.get("/")
        # The page must load successfully.
        self.assertEqual(response.status_code, 200)
        # Request the active mode endpoint.
        response = self.client.get("/api/mode")
        # The endpoint must answer successfully.
        self.assertEqual(response.status_code, 200)
        # Parse the JSON body.
        data = response.get_json()
        # The default mode must be image capture.
        self.assertEqual(data["mode"], "images")
        # Check that every live setting is included.
        for key in ("live_interval_ms", "live_width", "live_height", "live_quality"):
            # Each live setting must be present in the response.
            self.assertIn(key, data)

    # Check that the live viewer page contains the stream image and the disclaimer.
    def test_live_viewer_page(self):
        # Request the live viewer page.
        response = self.client.get("/live")
        # The viewer page must load successfully.
        self.assertEqual(response.status_code, 200)
        # The HTML must include the live stream image element.
        self.assertIn(b'id="liveImage"', response.data)
        # The HTML must include the ethical disclaimer block.
        self.assertIn(b'class="disclaimer"', response.data)

    # Check that image mode saves a received JPEG and counts it.
    def test_image_capture(self):
        # Build a JSON data URL containing tiny fake JPEG bytes.
        payload = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8JPEG").decode()
        # Send the frame to the server.
        response = self.client.post("/frame", json={"image": payload})
        # The frame must be accepted.
        self.assertEqual(response.status_code, 200)
        # Parse the JSON answer.
        data = response.get_json()
        # The server must report success.
        self.assertTrue(data["ok"])
        # Build the expected file path.
        saved = os.path.join(self.tmp.name, data["file"])
        # The capture file must exist on disk.
        self.assertTrue(os.path.isfile(saved))
        # Read the saved file contents.
        with open(saved, "rb") as handle:
            # The stored bytes must match the sent bytes.
            self.assertEqual(handle.read(), b"\xff\xd8JPEG")
        # The capture counter must be incremented.
        self.assertEqual(self.mod.CAPTURE_COUNT, 1)

    # Check that an invalid image payload is rejected with HTTP 400.
    def test_invalid_image_rejected(self):
        # Send a JSON body that is not an image data URL.
        response = self.client.post("/frame", json={"image": "not-an-image"})
        # The server must refuse the request.
        self.assertEqual(response.status_code, 400)

    # Check the full video recording flow: start, chunks, stop.
    def test_video_recording_flow(self):
        # Switch the server to video recording mode.
        self.mod.MODE = "video"
        # Image frames must be refused in video mode.
        response = self.client.post("/frame", json={"image": "data:image/jpeg;base64,AA=="})
        # The server must answer with a conflict error.
        self.assertEqual(response.status_code, 409)
        # Start a new WebM recording.
        response = self.client.post("/video/start", json={"mime": "video/webm;codecs=vp8"})
        # The recording must start successfully.
        self.assertEqual(response.status_code, 200)
        # Parse the start response.
        start_info = response.get_json()
        # The generated file must use the .webm extension.
        self.assertTrue(start_info["file"].endswith(".webm"))
        # Send two chunks in order.
        for part in (b"hello-", b"video"):
            # Encode the chunk as base64 JSON.
            chunk = base64.b64encode(part).decode()
            # Upload the chunk.
            response = self.client.post("/video/chunk", json={"chunk": chunk})
            # Each chunk must be accepted.
            self.assertEqual(response.status_code, 200)
        # Stop the recording.
        response = self.client.post("/video/stop")
        # The stop request must succeed.
        self.assertEqual(response.status_code, 200)
        # Parse the stop response.
        info = response.get_json()
        # The total size must match the sent chunks.
        self.assertEqual(info["size"], 11)
        # Open the saved video file.
        with open(os.path.join(self.tmp.name, info["file"]), "rb") as handle:
            # The file must contain the chunks in order.
            self.assertEqual(handle.read(), b"hello-video")
        # Stopping again without an active recording must fail.
        self.assertEqual(self.client.post("/video/stop").status_code, 409)

    # Check that an MP4 MIME type selects the .mp4 extension.
    def test_mp4_extension_selected_from_mime(self):
        # Start a recording that announces MP4.
        response = self.client.post("/video/start", json={"mime": "video/mp4"})
        # The recording must start successfully.
        self.assertEqual(response.status_code, 200)
        # The file must end with .mp4.
        self.assertTrue(response.get_json()["file"].endswith(".mp4"))
        # Close the recording to reset the global state.
        self.client.post("/video/stop")

    # Check that live mode keeps frames in memory and writes nothing to disk.
    def test_live_mode_stores_frame_in_memory(self):
        # Switch the server to live mode.
        self.mod.MODE = "live"
        # Send a raw JPEG frame.
        response = self.client.post("/frame", data=b"\xff\xd8LIVE", content_type="image/jpeg")
        # The frame must be accepted.
        self.assertEqual(response.status_code, 200)
        # The response must confirm live storage.
        self.assertEqual(response.get_json(), {"ok": True, "live": True})
        # The latest live frame must be stored in memory.
        self.assertEqual(self.mod.LIVE_FRAME, b"\xff\xd8LIVE")
        # The capture folder must stay empty.
        self.assertEqual(os.listdir(self.tmp.name), [])
        # A raw body that is not a JPEG must be rejected.
        invalid = self.client.post("/frame", data=b"not-jpeg", content_type="image/jpeg")
        # The server must answer with HTTP 400.
        self.assertEqual(invalid.status_code, 400)

    # Check that /stream returns a valid multipart MJPEG part.
    def test_stream_emits_multipart_jpeg(self):
        # Switch the server to live mode.
        self.mod.MODE = "live"
        # Store one live frame before opening the stream.
        self.client.post("/frame", data=b"\xff\xd8STREAM", content_type="image/jpeg")
        # Open the streaming response without buffering it.
        response = self.client.get("/stream", buffered=False)
        # The stream must open successfully.
        self.assertEqual(response.status_code, 200)
        # The content type must be a multipart mixed-replace stream.
        self.assertTrue(response.headers["Content-Type"].startswith("multipart/x-mixed-replace"))
        # Read the first chunk produced by the generator.
        chunk = next(iter(response.response))
        # Close the streaming response.
        response.close()
        # The chunk must contain the JPEG part header.
        self.assertIn(b"Content-Type: image/jpeg", chunk)
        # The chunk must contain the stored JPEG bytes.
        self.assertIn(b"\xff\xd8STREAM", chunk)

    # Check that LAN and WAN bind addresses are defined as expected.
    def test_bind_hosts_for_lan_and_wan(self):
        # The LAN server must expose the server on every interface.
        self.assertEqual(self.mod.BIND_HOST, "0.0.0.0")
        # LAN exposure must be reported as active for the wildcard address.
        self.assertTrue(self.mod.is_lan_exposed())
        # The WAN local server must stay on loopback so only the tunnel reaches it.
        self.assertEqual(self.mod.WAN_LOCAL_HOST, "127.0.0.1")
        # Switching BIND_HOST to loopback must report local-only mode.
        self.mod.BIND_HOST = "127.0.0.1"
        # Loopback must not be considered LAN exposed.
        self.assertFalse(self.mod.is_lan_exposed())

    # Check that LAN address detection returns a clean list of IPv4 addresses.
    def test_lan_ip_detection(self):
        # Ask the module for the detected LAN addresses.
        ips = self.mod.get_lan_ips()
        # The helper must always return a list.
        self.assertIsInstance(ips, list)
        # Every returned entry must be a non-loopback IPv4 string.
        for ip in ips:
            # Loopback addresses must never be advertised as LAN links.
            self.assertFalse(ip.startswith("127."))
            # The address must contain four numeric parts.
            self.assertEqual(len(ip.split(".")), 4)
        # The list must not contain duplicates.
        self.assertEqual(len(ips), len(set(ips)))

    # Check that the best-effort ufw probe always returns a boolean and never raises.
    def test_ufw_probe_is_safe(self):
        # The firewall check must return a boolean on every system.
        self.assertIsInstance(self.mod.ufw_port_looks_blocked(3333), bool)

    # Check that the main menu shows separate LAN and WAN server options.
    def test_menu_lists_lan_and_wan_options(self):
        # Capture everything printed by the menu.
        output = io.StringIO()
        # Run the menu while redirecting stdout into the buffer.
        with contextlib.redirect_stdout(output):
            # Print the menu without waiting for input.
            self.mod.show_menu()
        # Read the captured text.
        text = output.getvalue()
        # The first option must start the server on the LAN.
        self.assertIn("[1]", text)
        # Check the LAN label.
        self.assertIn("Start server on LAN", text)
        # The second option must start the server on the WAN.
        self.assertIn("[2]", text)
        # Check the WAN label.
        self.assertIn("Start server on WAN", text)
        # The old bind-address option must be gone from the menu.
        self.assertNotIn("Change bind address", text)

    # Check the WAN tunnel submenu accepts cloudflared, ngrok and cancellation.
    def test_choose_tunnel_provider(self):
        # Choosing 1 must select cloudflared.
        with mock.patch("builtins.input", return_value="1"):
            # Run the submenu with a captured stdout to keep test output clean.
            with contextlib.redirect_stdout(io.StringIO()):
                # Ask for the provider.
                self.assertEqual(self.mod.choose_tunnel_provider(), "cloudflared")
        # Choosing 2 must select ngrok.
        with mock.patch("builtins.input", return_value="2"):
            # Run the submenu with a captured stdout.
            with contextlib.redirect_stdout(io.StringIO()):
                # Ask for the provider.
                self.assertEqual(self.mod.choose_tunnel_provider(), "ngrok")
        # Choosing 0 must cancel.
        with mock.patch("builtins.input", return_value="0"):
            # Run the submenu with a captured stdout.
            with contextlib.redirect_stdout(io.StringIO()):
                # Ask for the provider.
                self.assertIsNone(self.mod.choose_tunnel_provider())

    # Check that tunnel commands target localhost with the right scheme and flags.
    def test_tunnel_commands_for_https_and_http(self):
        # Build the cloudflared HTTPS command.
        cloud_https = self.mod.tunnel_command("cloudflared", "/usr/bin/cloudflared", True, 3333)
        # The target must use HTTPS on localhost.
        self.assertIn("https://127.0.0.1:3333", cloud_https)
        # cloudflared must skip the self-signed certificate check.
        self.assertIn("--no-tls-verify", cloud_https)
        # cloudflared must use http2 for restrictive networks.
        self.assertIn("http2", cloud_https)
        # Build the cloudflared HTTP command.
        cloud_http = self.mod.tunnel_command("cloudflared", "/usr/bin/cloudflared", False, 3333)
        # The target must use plain HTTP.
        self.assertIn("http://127.0.0.1:3333", cloud_http)
        # No TLS override is needed for plain HTTP.
        self.assertNotIn("--no-tls-verify", cloud_http)
        # Build the ngrok HTTPS command.
        ngrok_https = self.mod.tunnel_command("ngrok", "/usr/bin/ngrok", True, 3333)
        # The upstream must use HTTPS on localhost.
        self.assertIn("https://127.0.0.1:3333", ngrok_https)
        # ngrok must be told to skip self-signed upstream verification.
        self.assertIn("--upstream-tls-verify=false", ngrok_https)
        # The log flags must make the public URL parseable.
        self.assertIn("--log=stdout", ngrok_https)
        # Build the ngrok HTTP command.
        ngrok_http = self.mod.tunnel_command("ngrok", "/usr/bin/ngrok", False, 3333)
        # The plain HTTP upstream is a host:port target.
        self.assertIn("127.0.0.1:3333", ngrok_http)
        # No TLS override is needed for plain HTTP.
        self.assertNotIn("--upstream-tls-verify=false", ngrok_http)

    # Check that public URLs are parsed from cloudflared and ngrok log lines.
    def test_extract_public_url(self):
        # Cloudflared prints the trycloudflare URL inside box-drawing logs.
        cloud_line = "INF |  https://my-test-tunnel.trycloudflare.com  |"
        # The parser must extract the cloudflared URL.
        self.assertEqual(self.mod.extract_public_url("cloudflared", cloud_line), "https://my-test-tunnel.trycloudflare.com")
        # ngrok logfmt prints url= with a ngrok-free.dev hostname.
        ngrok_line = 't=2026 lvl=info msg="started tunnel" url=https://ferry-vest-engraved.ngrok-free.dev'
        # The parser must extract the ngrok URL.
        self.assertEqual(self.mod.extract_public_url("ngrok", ngrok_line), "https://ferry-vest-engraved.ngrok-free.dev")
        # Unrelated lines must not produce a fake URL.
        self.assertIsNone(self.mod.extract_public_url("cloudflared", "INF starting tunnel"))
        # Cloudflare's API hostname must be ignored in favor of the real quick-tunnel URL.
        api_line = "INF https://api.trycloudflare.com https://real-words.trycloudflare.com"
        # Only the random tunnel hostname must be returned.
        self.assertEqual(self.mod.extract_public_url("cloudflared", api_line), "https://real-words.trycloudflare.com")

    # Check that the ngrok auth-token is saved through ngrok config add-authtoken.
    def test_ngrok_token_configured_in_background(self):
        # Build a successful subprocess result.
        done = mock.Mock(returncode=0, stdout="", stderr="")
        # Fake the hidden token prompt and the ngrok configuration command.
        with mock.patch("getpass.getpass", return_value="test-token-123"), mock.patch("subprocess.run", return_value=done) as runner:
            # Configure the token through the helper.
            self.assertTrue(self.mod.configure_ngrok_token("/usr/bin/ngrok"))
        # ngrok must have been called with config add-authtoken and the entered token.
        runner.assert_called_once_with(["/usr/bin/ngrok", "config", "add-authtoken", "test-token-123"], capture_output=True, text=True, timeout=30)
        # An empty token must cancel without calling ngrok.
        with mock.patch("getpass.getpass", return_value="   "), mock.patch("subprocess.run") as runner:
            # Empty input must be rejected.
            self.assertFalse(self.mod.configure_ngrok_token("/usr/bin/ngrok"))
        # No subprocess must run for an empty token.
        runner.assert_not_called()
        # A failing ngrok command must report failure.
        failed = mock.Mock(returncode=1, stdout="", stderr="invalid token")
        with mock.patch("getpass.getpass", return_value="bad-token"), mock.patch("subprocess.run", return_value=failed):
            # The helper must return False on a rejected token.
            self.assertFalse(self.mod.configure_ngrok_token("/usr/bin/ngrok"))
        # A hung configuration command must fail cleanly without echoing the token.
        timed_out = subprocess.TimeoutExpired(["ngrok", "config", "add-authtoken", "secret-token"], 30)
        output = io.StringIO()
        with mock.patch("getpass.getpass", return_value="secret-token"), mock.patch("subprocess.run", side_effect=timed_out), contextlib.redirect_stdout(output):
            # The helper must return False on timeout.
            self.assertFalse(self.mod.configure_ngrok_token("/usr/bin/ngrok"))
        # The secret token must not be printed in the timeout message.
        self.assertNotIn("secret-token", output.getvalue())

    # Check that DNS timeout errors produce an actionable hint only when relevant.
    def test_tunnel_dns_hint(self):
        # Simulate the ngrok DNS timeout line from a flaky hotspot.
        line = 'lvl=eror msg="failed to reconnect session" err="dial tcp: lookup connect.ngrok-agent.com: i/o timeout"'
        # The helper must return a hint mentioning DNS and cloudflared.
        hint = self.mod.tunnel_dns_hint(line)
        # The hint must exist and contain the diagnostic command.
        self.assertIsNotNone(hint)
        # Check the resolution test command is included.
        self.assertIn("getent ahostsv4 connect.ngrok-agent.com", hint)
        # Check the cloudflared fallback is suggested.
        self.assertIn("cloudflared", hint)
        # A missing-host error must also be recognized.
        self.assertIsNotNone(self.mod.tunnel_dns_hint("lookup connect.ngrok-agent.com: no such host"))
        # Unrelated update warnings must not trigger the DNS hint.
        self.assertIsNone(self.mod.tunnel_dns_hint('lvl=warn msg="failed to check for update" err="context deadline exceeded"'))

    # Check that tunnel clients are found in the local .tools folder when not on PATH.
    def test_find_tunnel_tool_uses_local_tools_folder(self):
        # Store the current tools directory and point it at the temporary folder.
        original = self.mod.TOOLS_DIR
        # Use a folder inside the test temporary directory.
        self.mod.TOOLS_DIR = self.tmp.name
        # Create a fake local cloudflared executable.
        local_tool = os.path.join(self.tmp.name, "cloudflared")
        # Write a minimal executable file.
        with open(local_tool, "w", encoding="utf-8") as handle:
            # Add a trivial shebang so the file is a valid script.
            handle.write("#!/bin/sh\nexit 0\n")
        # Make the fake binary executable.
        os.chmod(local_tool, 0o755)
        # Hide system-wide installations to force the local lookup.
        with mock.patch("shutil.which", return_value=None):
            # The helper must return the local binary path.
            self.assertEqual(self.mod.find_tunnel_tool("cloudflared"), local_tool)
        # Restore the original tools directory.
        self.mod.TOOLS_DIR = original

    # Check that HTTPS is on by default and that the toggle generates a usable certificate.
    @unittest.skipUnless(shutil.which("openssl"), "openssl is required to generate certificates")
    def test_https_enabled_by_default_and_toggle(self):
        # HTTPS must be enabled by default.
        self.assertTrue(self.mod.HTTPS_ENABLED)
        # The default URL scheme must be HTTPS.
        self.assertEqual(self.mod.url_scheme(), "https")
        # Turning the toggle off must switch back to plain HTTP without creating files.
        self.mod.toggle_https()
        # HTTPS must now be disabled.
        self.assertFalse(self.mod.HTTPS_ENABLED)
        # The URL scheme must be plain HTTP.
        self.assertEqual(self.mod.url_scheme(), "http")
        # Redirect the certificate folder into the temporary directory.
        self.mod.CERT_DIR = os.path.join(self.tmp.name, "certs")
        # Point the certificate path to the temporary folder.
        self.mod.CERT_FILE = os.path.join(self.mod.CERT_DIR, "cert.pem")
        # Point the private key path to the temporary folder.
        self.mod.KEY_FILE = os.path.join(self.mod.CERT_DIR, "key.pem")
        # Enable HTTPS through the menu handler (generates the certificate).
        self.mod.toggle_https()
        # HTTPS must be enabled again.
        self.assertTrue(self.mod.HTTPS_ENABLED)
        # The URL scheme must be HTTPS again.
        self.assertEqual(self.mod.url_scheme(), "https")
        # Both certificate files must exist.
        self.assertTrue(os.path.isfile(self.mod.CERT_FILE))
        # The private key file must exist too.
        self.assertTrue(os.path.isfile(self.mod.KEY_FILE))
        # Build a TLS server context that must accept the generated pair.
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        # Load the generated certificate and key (raises on a mismatch or bad file).
        context.load_cert_chain(self.mod.CERT_FILE, self.mod.KEY_FILE)


# Run the tests when the file is executed directly.
if __name__ == "__main__":
    # Start the unittest runner.
    unittest.main()
