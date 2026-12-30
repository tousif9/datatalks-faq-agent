"""Helpers shared by the evaluation scripts."""

import time


def run_with_retry(agent, prompt, attempts=4, wait=30):
    """Free-tier APIs rate limit; wait and try again instead of failing the run."""
    for attempt in range(attempts):
        try:
            return agent.run_sync(prompt)
        except Exception as error:  # noqa: BLE001 - provider errors vary
            if attempt == attempts - 1:
                raise
            print(f"  {type(error).__name__}: retrying in {wait}s")
            time.sleep(wait)
