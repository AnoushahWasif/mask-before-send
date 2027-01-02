"""`mask-before-send`: starts the service on this computer."""

import argparse
import logging
import secrets
import sys
from functools import partial

from ..masking import RULES, mask
from ..names import NamesNotAvailable, load_model


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mask-before-send", description="Hide personal details before an AI sees a text."
    )
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--model", default="qwen3:4b-instruct", help="a model that Ollama has")
    parser.add_argument("--ollama", default="http://127.0.0.1:11434", help="where Ollama listens")
    parser.add_argument(
        "--without-names", action="store_true", help="leave names of people visible"
    )
    options = parser.parse_args(arguments)
    if not 1024 <= options.port <= 65535:
        parser.error("the port has to be between 1024 and 65535")

    try:
        import uvicorn

        from .app import PAGE, create_app
        from .model import Ollama
    except ImportError:
        print("The service needs: pip install mask-before-send[api]", file=sys.stderr)
        return 1

    try:
        ollama = Ollama(options.ollama, options.model)
    except ValueError as error:
        parser.error(str(error))

    if options.without_names:
        print("Names of people will NOT be hidden.")
    else:
        print("Getting the model that finds names. The first time takes a while.")
        try:
            load_model()
        except NamesNotAvailable:
            print(
                "Finding names needs: pip install mask-before-send[names]\n"
                "To go without, and leave names visible, add --without-names.",
                file=sys.stderr,
            )
            return 1

    logging.basicConfig(format="%(asctime)s %(message)s", level=logging.WARNING)
    logging.getLogger("mask_before_send").setLevel(logging.INFO)
    token = secrets.token_urlsafe(32)
    app = create_app(
        token,
        options.port,
        ollama,
        hide=partial(mask, recognizers=RULES) if options.without_names else mask,
        names_hidden=not options.without_names,
    )
    print(f"Listening on http://127.0.0.1:{options.port}, only for this computer.")
    if (PAGE / "index.html").is_file():
        print(f"Open http://127.0.0.1:{options.port}/#token={token}")
    else:
        print("The web page isn't built, see the README. Programs can use the service already.")
    print(f"Token, new at every start: {token}")
    # No choice of address on purpose: there is one user, and no encryption.
    uvicorn.run(app, host="127.0.0.1", port=options.port, log_config=None, access_log=False)
    return 0
