"""Train the hybrid residual pipeline and register artifacts."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from carbonq.train import run_training_pipeline

if __name__ == "__main__":
    run_training_pipeline()
