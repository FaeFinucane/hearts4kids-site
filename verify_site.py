"""Validate real build output: links, referenced assets, integrity, and publish boundaries."""
import argparse
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"


class References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []
        self.ids = set()
        self.has_title = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.has_title |= tag == "title"
        if "id" in attrs:
            self.ids.add(attrs["id"])
        for key in ("href", "src", "action", "poster"):
            if attrs.get(key):
                self.urls.append(attrs[key])
        if attrs.get("srcset"):
            self.urls.extend(item.split()[0] for item in attrs["srcset"].split(",") if item.strip())
        self.urls.extend(re.findall(r"url\(['\"]?([^'\")]+)", attrs.get("style", "")))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-path", default="")
    args = parser.parse_args()
    base = "/" + args.base_path.strip("/") if args.base_path.strip("/") else ""
    config = json.loads((ROOT / "content/site.json").read_text())
    manifest = json.loads((ROOT / "public-content-manifest.json").read_text())
    errors = []
    references = 0
    html_files = list(SITE.rglob("*.html"))
    parsed = {}
    for path in html_files:
        html = path.read_text()
        inspector = References()
        inspector.feed(html)
        parsed[path] = inspector
        if not inspector.has_title:
            errors.append(f"Missing title: {path.relative_to(SITE)}")
        if re.search(r"52\.62\.31\.35|3\.104\.48\.242|\[wpforms\b|\[caption\b|\[gallery\b", html):
            errors.append(f"Old server reference or shortcode: {path.relative_to(SITE)}")
        if "/wp-content/" in html:
            errors.append(f"WordPress asset path in current page: {path.relative_to(SITE)}")
    for path, inspector in parsed.items():
        for value in inspector.urls:
            url = urlsplit(value)
            if url.scheme in ("mailto", "tel"):
                continue
            if url.netloc and url.hostname not in (config["domain"], "hearts4kids.org.nz"):
                continue
            if url.scheme and url.scheme not in ("https", "http"):
                errors.append(f"Unsafe URL scheme: {value}")
                continue
            target_path = unquote(url.path)
            # Canonical and Open Graph URLs refer to the final custom domain, independent of preview base path.
            if not url.netloc and target_path.startswith("/") and base:
                if target_path == base or target_path.startswith(base + "/"):
                    target_path = target_path[len(base):] or "/"
                else:
                    errors.append(f"Missing preview base path: {value}")
                    continue
            target = (SITE / target_path.lstrip("/")) if target_path.startswith("/") else (path.parent / target_path)
            if not target_path:
                target = path
            target = target.resolve()
            if not target.is_relative_to(SITE.resolve()):
                errors.append(f"URL escapes site: {value}")
                continue
            if target.is_dir():
                target /= "index.html"
            references += 1
            if not target.is_file():
                errors.append(f"Missing target from {path.relative_to(SITE)}: {value}")
            elif url.fragment and target.suffix == ".html" and target in parsed:
                if unquote(url.fragment) not in parsed[target].ids:
                    errors.append(f"Missing fragment from {path.relative_to(SITE)}: {value}")
    forbidden = {".php", ".sql", ".ibd", ".pem", ".key", ".log", ".wpress", ".py", ".pyc"}
    for path in SITE.rglob("*"):
        if path.is_symlink() or path.suffix.lower() in forbidden or "private" in path.relative_to(SITE).parts:
            errors.append(f"Private or executable file in public build: {path.relative_to(SITE)}")
    for asset in manifest["public_assets"]:
        target = SITE / asset["path"].lstrip("/")
        if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != asset["sha256"]:
            errors.append(f"Media integrity mismatch: {asset['path']}")
    for page in config["pages"]:
        target = SITE / page["path"].strip("/") / "index.html"
        if not target.is_file():
            errors.append(f"Published page missing: {page['path']}")
    for missing in manifest["missing_assets"]:
        errors.append(f"Unrecovered media: {missing}")
    if (SITE / "wp-content").exists():
        errors.append("WordPress upload directory exists in the public build")
    redirects = json.loads((SITE / "assets/legacy-redirects.json").read_text())
    for original, destination in redirects.items():
        if not destination.startswith("/assets/") or not (SITE / destination.lstrip("/")).is_file():
            errors.append(f"Invalid legacy media destination: {original}")
    for asset in manifest["public_assets"]:
        if not asset["path"].startswith(("/assets/images/", "/assets/documents/")):
            errors.append(f"Media outside the new asset folders: {asset['path']}")
        if "original_path" in asset and redirects.get(asset["original_path"]) != asset["path"]:
            errors.append(f"Missing original media URL mapping: {asset['original_path']}")
    result = {"html_files": len(html_files), "local_references_checked": references,
              "media_files_verified": len(manifest["public_assets"]), "errors": errors,
              "legacy_media_destinations_verified": len(redirects),
              "site_bytes": sum(p.stat().st_size for p in SITE.rglob("*") if p.is_file())}
    print(json.dumps(result, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
