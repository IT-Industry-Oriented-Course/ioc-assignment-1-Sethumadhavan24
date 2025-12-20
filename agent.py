from function_agent import run_agent

# Backwards compatible wrapper
def run_agent_wrapper(query: str, dry_run: bool = False):
    return run_agent(query, dry_run=dry_run)

# Keep original name expected by api_simulator
def run_agent(query: str):
    return run_agent_wrapper(query)

