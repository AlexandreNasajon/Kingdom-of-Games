
import train_alpha_1000
import logging

# Patch constants for quick verification
train_alpha_1000.ITERATIONS = 1
train_alpha_1000.EPISODES_PER_ITER = 1
train_alpha_1000.EVAL_MATCHES = 1
train_alpha_1000.MCTS_SIMS = 5
train_alpha_1000.EVAL_MCTS_SIMS = 5
train_alpha_1000.EPOCHS = 1
train_alpha_1000.BATCH_SIZE = 4

if __name__ == "__main__":
    print("Running training verification...")
    train_alpha_1000.run_training_loop()
    print("Verification complete!")
