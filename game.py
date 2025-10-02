import numpy as np
from player import Player
from bot_ai import MonteCarloBot, AlphaBetaBot, RandomBot
import hashlib

ROWS, COLS = 5, 6
PLAYER_SYMBOLS = {1: "X", 2: "O", 0: " "}


class Board:
    def __init__(self):
        self.rows = ROWS
        self.cols = COLS
        self.grid = np.zeros((ROWS, COLS), dtype=int)

    def get_valid_moves(self):
        return [col for col in range(COLS) if self.grid[0][col] == 0]

    def drop_piece(self, col, player):
        for row in range(ROWS - 1, -1, -1):
            if self.grid[row][col] == 0:
                self.grid[row][col] = player
                return row, col
        return None, None

    def shift_row(self, row, direction, verbose=True):
        if verbose:
            print(f"Shifting row {row + 1} to the {'left' if direction == -1 else 'right'}")
        row_to_shift = self.rows - row - 1
        original_row = self.grid[row_to_shift].copy()
        self.grid[row_to_shift] = np.roll(self.grid[row_to_shift], direction)
        if direction == -1:
            self.grid[row_to_shift, -1] = original_row[0]
        elif direction == 1:
            self.grid[row_to_shift, 0] = original_row[-1]
        self.apply_gravity()

    def copy(self):
        board_copy = Board()
        board_copy.grid = np.copy(self.grid)  # Using numpy to copy the grid
        return board_copy

    def display(self):
        print("\nCurrent Board:")
        print("  ", end="")
        for col in range(COLS):
            print(f" {col + 1}   ", end="")
        print()
        separator = "-" * 31
        print(separator)
        for row in range(ROWS):
            print("|", end=" ")
            for col in range(COLS):
                piece = PLAYER_SYMBOLS[self.grid[row][col]]
                print(f" {piece} |", end=" ")
            print(f" {ROWS - row}")
            print(separator)

    def apply_gravity(self):
        for col in range(COLS):
            for row in range(ROWS - 2, -1, -1):
                if self.grid[row, col] != 0:
                    r = row
                    while r < ROWS - 1 and self.grid[r + 1, col] == 0:
                        self.grid[r + 1, col] = self.grid[r, col]
                        self.grid[r, col] = 0
                        r += 1

    def get_hash(self):
        """Generate a unique hash for the board state."""
        board_string = ''.join(str(cell) for row in self.grid for cell in row)  # Flatten board to a string
        return hashlib.md5(board_string.encode()).hexdigest()  # Hash for fast lookup

    def is_game_over(self):
        """Returns True if the game is over (either a win or a full board)."""
        if self.check_winner(1) or self.check_winner(2):
            return True  # A player has won or a draw was detected.
        if all(self.grid[0, col] != 0 for col in range(COLS)):
            return True  # The board is full (draw).
        return False

    def check_winner(self, player_number):
        """
        Checks for a win for both players (1 and 2). If a row shift causes both players
        to have a four-in-a-row simultaneously, it returns "draw".
        """
        winners = set()
        for player in [1, 2]:
            # Horizontal Check (with wrap-around)
            for row in range(ROWS):
                for col in range(COLS):
                    if all(self.grid[row, (col + i) % COLS] == player for i in range(4)):
                        winners.add(player)
            # Vertical Check
            for col in range(COLS):
                for row in range(ROWS - 3):
                    if all(self.grid[row + i, col] == player for i in range(4)):
                        winners.add(player)
            # Diagonal Check (/) with wrap-around for columns
            for row in range(ROWS - 3):
                for col in range(COLS):
                    if all(self.grid[row + i, (col + i) % COLS] == player for i in range(4)):
                        winners.add(player)
            # Diagonal Check (\) with wrap-around for columns
            for row in range(3, ROWS):
                for col in range(COLS):
                    if all(self.grid[row - i, (col + i) % COLS] == player for i in range(4)):
                        winners.add(player)
        if len(winners) == 1:
            return winners.pop()
        elif len(winners) > 1:
            return "draw"
        else:
            return None


def choose_bot_type():
    """Prompt the user to choose an AI bot type."""
    print("\nChoose your AI opponent:")
    print("1. Alpha-Beta Pruning Bot")
    print("2. Monte Carlo Bot")
    print("3. Random Bot")
    while True:
        choice = input("Enter your choice (1-3): ").strip()
        if choice == '1':
            return AlphaBetaBot(player_number=2)
        elif choice == '2':
            return MonteCarloBot(player_number=2)
        elif choice == '3':
            return RandomBot(player_number=2)
        else:
            print("Invalid choice. Please enter 1, 2 or 3.")


def play_game():
    game_mode = input("Choose game mode (1: Human vs Human, 2: Human vs Bot): ").strip()
    board = Board()

    # Determine the players based on the game mode.
    if game_mode == "1":
        player_1 = Player('human')
        player_2 = Player('human')
    elif game_mode == "2":
        first_or_second = input("Do you want to play first (1) or second (2)? Enter 1 or 2: ").strip()
        if first_or_second == "1":
            player_1 = Player('human')
            player_2 = choose_bot_type()
        elif first_or_second == "2":
            player_1 = choose_bot_type()
            player_2 = Player('human')
        else:
            print("Invalid choice. Defaulting to Human playing first.")
            player_1 = Player('human')
            player_2 = choose_bot_type()
    else:
        print("Invalid mode selected. Defaulting to Human vs Human.")
        player_1 = Player('human')
        player_2 = Player('human')

    # The players are stored as player_1 and player_2.
    # We use 'current_player' directly to decide whether to use bot logic or human input.
    current_player = player_1
    current_player_number = 1
    total_moves = 0

    while True:
        print(f"\nPlayer {current_player_number} ({PLAYER_SYMBOLS[current_player_number]})'s turn")

        if isinstance(current_player, Player):
            # Human move
            while True:
                try:
                    col = int(input(f"Choose a column (1-{COLS}): ")) - 1
                    if col in board.get_valid_moves():
                        row, col = board.drop_piece(col, current_player_number)
                        total_moves += 1
                        break
                    else:
                        print("Invalid move! Try again.")
                except ValueError:
                    print("Please enter a valid number.")
        else:
            # Bot move
            print("\nBot is thinking...")
            move = current_player.get_best_move(board)
            drop, shift = move  # Unpack the move.
            print(f"Bot chose column {drop + 1}.")
            row, col = board.drop_piece(drop, current_player_number)
            board.display()

            # Check for win after the drop.
            if board.check_winner(current_player_number):
                print(f"\nPlayer {current_player_number} ({PLAYER_SYMBOLS[current_player_number]}) wins!")
                break

            if shift is not None:
                row_to_shift, direction = shift
                board.shift_row(row_to_shift, direction)
            else:
                print("Bot chose not to shift.")
            total_moves += 1

        board.display()

        # Check win or draw condition.
        winner = board.check_winner(1) or board.check_winner(2)
        if winner:
            if winner == "draw":
                print("\nThe board has a simultaneous win, resulting in a draw!")
            else:
                print(f"\nPlayer {winner} ({PLAYER_SYMBOLS[winner]}) wins!")
            break

        if total_moves == ROWS * COLS:
            print("\nThe board is full and there is no winner. It's a draw!")
            break

        # If the current player is human, ask if they want to perform an extra row shift.
        if isinstance(current_player, Player):
            shift_input = input("Do you want to shift a row? (y/n): ").strip().lower()
            if shift_input == "y":
                while True:
                    try:
                        row_to_shift = int(input(f"Choose a row to shift (1-{ROWS}): ")) - 1
                        if 0 <= row_to_shift < ROWS:
                            direction = input("Shift left (l) or right (r)?: ").strip().lower()
                            if direction == "l":
                                board.shift_row(row_to_shift, -1)
                                board.display()
                                break
                            elif direction == "r":
                                board.shift_row(row_to_shift, 1)
                                board.display()
                                break
                            else:
                                print("Invalid direction! Choose 'l' or 'r'.")
                        else:
                            print("Invalid row number! Try again.")
                    except ValueError:
                        print("Please enter a valid row number.")
            # Check win after a human shift.
            winner = board.check_winner(1) or board.check_winner(2)
            if winner:
                if winner == "draw":
                    print("\nThe board has a simultaneous win, resulting in a draw!")
                else:
                    print(f"\nPlayer {winner} ({PLAYER_SYMBOLS[winner]}) wins!")
                break

            if total_moves == ROWS * COLS:
                print("\nThe board is full and there is no winner. It's a draw!")
                break

        # Switch players.
        current_player = player_2 if current_player == player_1 else player_1
        current_player_number = 2 if current_player_number == 1 else 1

if __name__ == "__main__":
    play_game()
