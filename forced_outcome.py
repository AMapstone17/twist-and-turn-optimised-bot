import time
from bot_ai import AlphaBetaBot
from game import Board

def convert_move_to_human(move):
    drop, shift = move
    drop_str = f"Column {drop + 1}"
    if shift is None:
        return f"Drop in {drop_str} | No shift"
    row, direction = shift
    dir_str = "left" if direction == -1 else "right"
    return f"Drop in {drop_str} | Shift row {row + 1} to the {dir_str}"

def announce_winner(winner, phase, player):
    if winner == "draw":
        print(f"\nGame is a draw (both connected simultaneously on the {phase}).\n")
    elif winner == player:
        print(f"\nPlayer {player} wins on the {phase}!\n")
    else:
        print(f"\nPlayer {winner} wins because of the {phase}!\n")

def play_self_game():
    bot1, bot2 = AlphaBetaBot(1), AlphaBetaBot(2)
    board      = Board()
    turn       = 1
    move_num   = 1

    print("\n--- Self-Play: AlphaBetaBot vs AlphaBetaBot ---\n")
    while board.get_valid_moves() and not board.is_game_over():
        bot   = bot1 if turn == 1 else bot2
        move  = bot.get_best_move(board)
        print(f"Move {move_num}: Player {turn} → {convert_move_to_human(move)}\n")

        # 1) Drop
        board.drop_piece(move[0], turn)
        print("After drop:")
        board.display()

        # Check for any win/draw after the drop
        winner = board.check_winner(1)
        if winner:
            announce_winner(winner, "drop", turn)
            return

        # 2) Shift (if any)
        if move[1] is not None:
            row, direction = move[1]
            print(f"Applying shift on row {row+1} {'←' if direction==-1 else '→'}")
            board.shift_row(row, direction, verbose=True)
            print("After shift:")
            board.display()

            # Check for any win/draw after the shift
            winner = board.check_winner(1)
            if winner:
                announce_winner(winner, "shift", turn)
                return
        else:
            print("No shift this turn.")

        # Next turn
        turn     = 3 - turn
        move_num += 1
        time.sleep(0.3)

    # No moves or game_over (but no winner found)
    if not board.get_valid_moves():
        print("\nNo more moves—draw!\n")
    else:
        print("\nGame over condition reached with no winner.\n")

if __name__ == "__main__":
    play_self_game()
