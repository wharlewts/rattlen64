"""Read a warm pipeline discovery session for independent hardware comparison."""
import run


def decode_candidate(group, nonce, log, silent):
    """Return unscored candidate words. The caller must compare aux against hardware."""
    if group not in run.PLATFORM or type(silent) is not bool:
        raise ValueError("expected a platform profile and explicit silent boolean")
    banners = [line for line in log.splitlines() if line.startswith(b"RATTLEN64_PIPELINE")]
    if banners != [b"RATTLEN64_PIPELINE enabled"] or not log.startswith(banners[0] + b"\n"):
        raise ValueError("expected one leading pipeline banner")
    return run._decode_session(group, nonce, log, warm=True, silent=silent, discovery=True)
