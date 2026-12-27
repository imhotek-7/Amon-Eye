"""Smoke tests for the Amon-Eye Flask server (no camera or browser required)."""

# Import base64 to build and decode frame chunks in tests.
import base64
# Import importlib.util to load the hyphenated Amon-Eye.py file as a module.
import importlib.util
# Import os to inspect files written by the server.
import os
# Import shutil to check whether the openssl binary is available.
import shutil
# Import ssl to validate the generated certificate and key pair.
import ssl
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

    # Check that binding defaults to the LAN and can be switched to local only.
    def test_bind_host_defaults_to_lan_and_can_change(self):
        # The default bind address must expose the server to the local network.
        self.assertEqual(self.mod.BIND_HOST, "0.0.0.0")
        # LAN exposure must be reported as active for the wildcard address.
        self.assertTrue(self.mod.is_lan_exposed())
        # Simulate the user typing 127.0.0.1 in the bind address prompt.
        with mock.patch("builtins.input", return_value="127.0.0.1"):
            # Run the bind address change handler.
            self.mod.change_bind_host()
        # The bind address must now be local only.
        self.assertEqual(self.mod.BIND_HOST, "127.0.0.1")
        # LAN exposure must be reported as inactive.
        self.assertFalse(self.mod.is_lan_exposed())
        # Simulate an unsupported bind address entry.
        with mock.patch("builtins.input", return_value="192.168.1.50"):
            # Run the handler again; the unsupported value must be rejected.
            self.mod.change_bind_host()
        # The previous bind address must be kept.
        self.assertEqual(self.mod.BIND_HOST, "127.0.0.1")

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

    # Check that the startup tunnel tip always names the local target and a supported client.
    def test_tunnel_tip_builds_local_target(self):
        # Ask for the tip using the current module settings.
        tip = self.mod.tunnel_tip()
        # The tip must be a non-empty string.
        self.assertIsInstance(tip, str)
        # The tip must point the tunnel at the local server port.
        self.assertIn(f"127.0.0.1:{self.mod.PORT}", tip)
        # The tip must mention cloudflared or ngrok so the user knows what to install or run.
        self.assertTrue("cloudflared" in tip or "ngrok" in tip)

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
