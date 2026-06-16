"""
RailsConfig class for loading configurations and Colang rules.
"""

from pathlib import Path
import yaml


class RailsConfig:
    """Loads and holds the configuration for NeMo Guardrails."""

    def __init__(self, config_dir: str, config_data: dict, colang_flows: dict, colang_intents: dict, colang_bot_messages: dict) -> None:
        self.config_dir = Path(config_dir)
        self.config_data = config_data
        self.colang_flows = colang_flows  # user_intent -> bot_action
        self.colang_intents = colang_intents  # intent_name -> list of phrases
        self.colang_bot_messages = colang_bot_messages  # bot_action -> response string

    @classmethod
    def from_path(cls, path: str) -> "RailsConfig":
        """
        Loads the config.yml and all .co files from a directory.
        """
        config_path = Path(path)
        config_yml_path = config_path / "config.yml"
        
        config_data = {}
        if config_yml_path.exists():
            with open(config_yml_path, "r", encoding="utf-8") as f:
                try:
                    config_data = yaml.safe_load(f) or {}
                except Exception:
                    pass

        colang_flows = {}
        colang_intents = {}
        colang_bot_messages = {}

        # Parse all .co files in the directory
        for co_file in config_path.glob("*.co"):
            with open(co_file, "r", encoding="utf-8") as f:
                lines = f.readlines()
            
            current_intent = None
            current_action = None
            
            for line in lines:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                
                # Check for: define user ask about politics
                if line.startswith("define user "):
                    # e.g., define user ask about politics
                    parts = line.split(" ", 2)
                    if len(parts) > 2:
                        current_intent = parts[2].strip()
                        colang_intents[current_intent] = []
                    current_action = None
                
                # Check for: define bot refuse politics
                elif line.startswith("define bot "):
                    parts = line.split(" ", 2)
                    if len(parts) > 2:
                        current_action = parts[2].strip()
                    current_intent = None

                # Check for flow definition: define flow politics
                elif line.startswith("define flow "):
                    # A flow connects an intent to a bot action
                    # For simplicity, we just parse standard flows
                    # We can associate intents and actions in subsequent lines
                    pass

                # Parse strings under intents or actions
                elif line.startswith('"') and line.endswith('"'):
                    val = line[1:-1]
                    if current_intent:
                        colang_intents[current_intent].append(val)
                    elif current_action:
                        colang_bot_messages[current_action] = val

            # Setup flows based on matching names
            # If we have intent "ask about X" and action "refuse X", link them
            for intent in colang_intents.keys():
                action_name = f"refuse {intent.replace('ask about ', '')}"
                if action_name in colang_bot_messages:
                    colang_flows[intent] = action_name

        return cls(
            config_dir=str(config_path),
            config_data=config_data,
            colang_flows=colang_flows,
            colang_intents=colang_intents,
            colang_bot_messages=colang_bot_messages
        )
