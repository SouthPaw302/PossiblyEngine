"""Launch the navigator from any working directory, including Godot --path."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from possibly.navigator import main
if __name__=="__main__":
    main()
