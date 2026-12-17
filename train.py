"""Train (or re-train) both models:  python train.py [--tune] [--epochs 20]"""
import argparse
from ml import engine
p = argparse.ArgumentParser(); p.add_argument("--tune", action="store_true"); p.add_argument("--epochs", type=int, default=40)
a = p.parse_args(); engine.train_all(tune=a.tune, epochs=a.epochs)
