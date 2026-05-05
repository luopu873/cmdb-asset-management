import argparse
import logging
import sys
import yaml
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(description="CMDB Discovery Agent")
    parser.add_argument("--config", default="/app/config/agent.yml", help="Agent config file")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logger = logging.getLogger("cmdb-agent")

    config_path = Path(args.config)
    if config_path.exists():
        with open(config_path) as f:
            config = yaml.safe_load(f)
        logger.info("Loaded config from %s", config_path)
    else:
        logger.warning("Config not found at %s, using defaults", config_path)
        config = {}

    logger.info("CMDB Agent v0.1.0 starting...")
    logger.info("Agent ID: %s", config.get("agent_id", "agent-01"))
    logger.info("CMDB Server: %s", config.get("cmdb_server", "http://cmdb-api:8000"))

    # 占位：开发总监将实现实际采集逻辑
    while True:
        try:
            import time
            time.sleep(60)
        except KeyboardInterrupt:
            logger.info("Shutting down...")
            break

if __name__ == "__main__":
    sys.exit(main())
