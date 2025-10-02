import time
import random
import math
from collections import defaultdict

# Heuristic weights
WIN_SCORE = 100_000
FOUR_SCORE = 50_000
THREE_SCORE = 5_000
TWO_SCORE = 500
BLOCK_TWO = -501
BLOCK_THREE = -5_001
BLOCK_FOUR = -50_000
SHIFT_BONUS = 1_000
SURVIVAL_BONUS = 2_000   # bonus per ply of survivability

ROWS, COLS = 5, 6


class AlphaBetaBot:
    def __init__(self, player_number, max_depth=9, move_time_limit=50.0, survival_depth=2, deep_safety_time_limit=25.0):
        self.player = player_number
        self.opp = 3 - player_number
        self.max_depth = max_depth
        self.move_time_limit = move_time_limit
        self.survival_depth = survival_depth
        self.deep_safety_time_limit = deep_safety_time_limit

        # α–b / PVS state
        self.tt = {}
        self.killers = defaultdict(list)
        self.history = defaultdict(int)
        self.survival_map = {}  # map the move to the depth it survived

    # Apply a move on a copy of the board
    def apply_move(self, board, mv, player):
        b2 = board.copy()
        col, shift = mv
        b2.drop_piece(col, player)
        if shift:
            r, d = shift
            b2.shift_row(r, d, verbose=False)
        return b2

    def generate_moves(self, board):
        """
        Return all (col, shift) pairs:
        - shift is None, or (human_row, direction)
        We skip any (col,shift) where shifting that row would do nothing—
        except if your drop in that column lands exactly in that row,
        in which case the row will gain a piece and the shift can matter.
        """
        moves = []
        for col in board.get_valid_moves():
            # always allow a drop without shift
            moves.append((col, None))

            # figure out where a drop in this column would land
            drop_r = None
            for r in range(board.rows - 1, -1, -1):
                if board.grid[r][col] == 0:
                    drop_r = r
                    break

            # now only offer shifts on rows that either already have some piece in them, OR are exactly drop_r
            for human_row in range(board.rows):
                grid_row = board.rows - human_row - 1
                row_has_piece = any(board.grid[grid_row][c] != 0
                                    for c in range(board.cols))
                if not row_has_piece and grid_row != drop_r:
                    continue

                for d in (-1, +1):
                    moves.append((col, (human_row, d)))

        return moves

    # Threat Scanning
    def window_can_win(self, board, cells, pl):
        if all(board.grid[r][c] == pl for r, c in cells):
            return True
        for col in board.get_valid_moves():
            tmp = self.apply_move(board, (col, None), pl)
            if all(tmp.grid[r][c] == pl for r, c in cells):
                return True
        for col in board.get_valid_moves():
            for r in range(board.rows):
                for d in (-1, +1):
                    tmp = self.apply_move(board, (col, (r, d)), pl)
                    if all(tmp.grid[r2][c2] == pl for r2, c2 in cells):
                        return True
        return False

    def has_one_turn_win(self, board, pl):
        # horizontal
        for r in range(ROWS):
            for c in range(COLS):
                cells = [(r, (c + i) % COLS) for i in range(4)]
                if self.window_can_win(board, cells, pl):
                    return True
        # vertical
        for c in range(COLS):
            for r in range(ROWS - 3):
                cells = [(r + i, c) for i in range(4)]
                if self.window_can_win(board, cells, pl):
                    return True
        # diagonal /
        for r in range(ROWS - 3):
            for c in range(COLS):
                cells = [(r + i, (c + i) % COLS) for i in range(4)]
                if self.window_can_win(board, cells, pl):
                    return True
        # diagonal \
        for r in range(3, ROWS):
            for c in range(COLS):
                cells = [(r - i, (c + i) % COLS) for i in range(4)]
                if self.window_can_win(board, cells, pl):
                    return True
        return False

    # Survivability Check
    def is_survivable(self, board, player, depth):
        if depth == 0 or board.is_game_over():
            return board.check_winner(self.opp) != self.opp
        for mv in self.generate_moves(board):
            nb = self.apply_move(board, mv, player)
            if nb.check_winner(self.opp) == self.opp:
                continue
            forced_loss = False
            for opp_mv in self.generate_moves(nb):
                nb2 = self.apply_move(nb, opp_mv, self.opp)
                if not self.is_survivable(nb2, player, depth - 1):
                    forced_loss = True
                    break
            if not forced_loss:
                return True
        return False

    # Iterative Deep Safety
    def max_survivable_depth(self, board, player, target, deadline):
        last_ok = 0
        for d in range(1, target + 1):
            if time.time() > deadline:
                break
            if self.is_survivable(board, player, d):
                last_ok = d
            else:
                break
        return last_ok

    # Main move selection with survivability bonus
    def get_best_move(self, board):
        # reset search state
        self.tt.clear()
        self.killers.clear()
        self.history.clear()
        self.survival_map.clear()
        self.move_start = time.time()

        # 1) immediate self-win
        for mv in self.generate_moves(board):
            if self.apply_move(board, mv, self.player).check_winner(self.player):
                return mv

        all_moves = self.generate_moves(board)
        survival_stats = []  # will hold (mv, ok_depth)

        # 2) deep-safety filtering
        safety_deadline = self.move_start + self.deep_safety_time_limit
        survival_stats = []  # collect (mv, ok_depth)

        for mv in all_moves:
            if time.time() > safety_deadline:
                break

            nb = self.apply_move(board, mv, self.player)
            col, shift = mv
            hr, d = shift if shift else (None, None)

            # a) immediate loss
            res = nb.check_winner(self.player) or nb.check_winner(self.opp)
            # if the result is not you (opponent win or draw), filter it out
            if res is not None and res != self.player:
                continue

            # b) opponent wins next
            killer = None
            for om in self.generate_moves(nb):
                if self.apply_move(nb, om, self.opp).check_winner(self.opp) == self.opp:
                    killer = om
                    break
            if killer:
                kc, ksh = killer
                khr, kd = ksh if ksh else (None, None)
                continue

            # c) how deep does it remain survivable?
            ok_depth = self.max_survivable_depth(
                nb, self.player, self.survival_depth, safety_deadline
            )

            # immediately dead even at 1-ply
            if ok_depth < 1:
                continue

            survival_stats.append((mv, ok_depth))

        # now pick only those with the best survivability
        if survival_stats:
            best_d = max(depth for _, depth in survival_stats)
            safe_moves = [mv for mv, depth in survival_stats if depth == best_d]
        else:
            safe_moves = []

        moves = safe_moves if safe_moves else all_moves

        # build the ordered move list, favouring deeper survivability
        if survival_stats:
            # store into map for heuristic bonus later:
            self.survival_map = {mv: d for mv, d in survival_stats}
            # sort moves descending by survivability
            moves = [mv for mv, _ in sorted(survival_stats, key=lambda x: x[1], reverse=True)]
        else:
            moves = all_moves
            self.survival_map = {}

        # 3) α–b / PVS with iterative‐deepening
        best_mv, best_score = None, -math.inf
        root_hash = board.get_hash()

        for depth in range(1, self.max_depth + 1):
            if time.time() - self.move_start > self.move_time_limit:
                break
            mv, score = self._search(board, moves, depth, root_hash)
            if mv is not None and score > best_score:
                best_mv, best_score = mv, score

        return best_mv

    def _search(self, board, moves, depth, h_hash):
        ordered = []
        entry = self.tt.get(h_hash)
        if entry and entry['best_move'] in moves:
            ordered.append(entry['best_move'])
        for km in self.killers[depth]:
            if km in moves and km not in ordered:
                ordered.append(km)

        scored = []
        for mv in moves:
            if mv in ordered:
                continue
            b2 = self.apply_move(board, mv, self.player)
            # base heuristic
            val = self.evaluate_board(b2) + self.history.get(mv, 0)
            # shift bonus
            if mv[1] is not None:
                val += self.shift_delta(board, mv) * SHIFT_BONUS
            # survivability bonus
            val += self.survival_map.get(mv, 0) * SURVIVAL_BONUS
            scored.append((val, mv))

        scored.sort(reverse=True, key=lambda x: x[0])
        ordered += [mv for _, mv in scored]

        alpha, beta = -math.inf, math.inf
        best_mv, best_score = None, -math.inf

        for idx, mv in enumerate(ordered):
            if time.time() - self.move_start > self.move_time_limit:
                break
            b2 = self.apply_move(board, mv, self.player)
            h2 = b2.get_hash()

            if idx == 0:
                score = -self.negamax(b2, self.opp, depth - 1, -beta, -alpha, h2, depth)
            else:
                score = -self.negamax(b2,self.opp, depth - 1, -alpha - 1, -alpha, h2, depth)
                if alpha < score < beta:
                    score = -self.negamax(b2, self.opp, depth - 1, -beta, -score, h2, depth)

            if score > best_score:
                best_score, best_mv = score, mv
            alpha = max(alpha, best_score)
            if alpha >= beta:
                break

        return best_mv, best_score

    def negamax(self, board, side, depth, alpha, beta, h_hash, root_depth):
        if time.time() - self.move_start > self.move_time_limit:
            return 0

        winner = board.check_winner(1) or board.check_winner(2)
        if winner:
            return WIN_SCORE if winner == side else -WIN_SCORE

        if depth == 0 or board.is_game_over():
            val = self.evaluate_board(board)
            return val if side == self.player else -val

        entry = self.tt.get(h_hash)
        if entry and entry['depth'] >= depth:
            v, bnd = entry['value'], entry['bound']
            if bnd == 'EXACT':
                return v
            if bnd == 'LOWER':
                alpha = max(alpha, v)
            elif bnd == 'UPPER':
                beta = min(beta, v)
            if alpha >= beta:
                return v

        # immediate win check
        for mv in self.generate_moves(board):
            if self.apply_move(board, mv, side).check_winner(side):
                return WIN_SCORE

        best, best_mv = -math.inf, None
        for mv in self.generate_moves(board):
            b2 = self.apply_move(board, mv, side)
            h2 = b2.get_hash()
            val = -self.negamax(b2, 3 - side, depth - 1, -beta, -alpha, h2, root_depth)
            if val > best:
                best, best_mv = val, mv
            alpha = max(alpha, best)
            if alpha >= beta:
                kms = self.killers[root_depth]
                if mv not in kms:
                    kms.append(mv)
                    if len(kms) > 2:
                        kms.pop(0)
                self.history[mv] += 2 ** root_depth
                break

        # store in Transposition Table
        bound = 'EXACT'
        if best <= alpha:
            bound = 'UPPER'
        elif best >= beta:
            bound = 'LOWER'
        self.tt[h_hash] = {
            'value':     best,
            'depth':     depth,
            'bound':     bound,
            'best_move': best_mv
        }
        return best

    # Quiescence and Evaluation
    def quiescence(self, board, alpha, beta, color):
        stand = color * self.evaluate_board(board)
        if stand >= beta:
            return beta
        if stand > alpha:
            alpha = stand

        for r in range(board.rows):
            for d in (-1, +1):
                b2 = board.copy()
                b2.shift_row(r, d, verbose=False)
                if (self.has_one_turn_win(b2, self.player) or
                    self.has_one_turn_win(b2, self.opp)):
                    v = color * self.evaluate_board(b2)
                    if v >= beta:
                        return beta
                    if v > alpha:
                        alpha = v
        return alpha

    def evaluate_board(self, board):
        if board.check_winner(self.player):
            return WIN_SCORE
        if board.check_winner(self.opp):
            return -WIN_SCORE

        score = 0
        # horizontal windows
        for i in range(ROWS):
            for j in range(COLS):
                w = [board.grid[i][(j + k) % COLS] for k in range(4)]
                score += self.score_window(w)
        # vertical windows
        for j in range(COLS):
            for i in range(ROWS - 3):
                w = [board.grid[i + k][j] for k in range(4)]
                score += self.score_window(w)
        # diagonal /
        for i in range(ROWS - 3):
            for j in range(COLS):
                w = [board.grid[i + k][(j + k) % COLS] for k in range(4)]
                score += self.score_window(w)
        # diagonal \
        for i in range(3, ROWS):
            for j in range(COLS):
                w = [board.grid[i - k][(j + k) % COLS] for k in range(4)]
                score += self.score_window(w)

        return score

    def score_window(self, w):
        g = w.count(self.player)
        b = w.count(self.opp)
        e = w.count(0)
        if b == 0:
            if g == 4: return FOUR_SCORE
            if g == 3 and e == 1: return THREE_SCORE
            if g == 2 and e == 2: return TWO_SCORE
        if g == 0:
            if b == 4: return BLOCK_FOUR
            if b == 3 and e == 1: return BLOCK_THREE
            if b == 2 and e == 2: return BLOCK_TWO
        return 0

    def count_windows(self, board, pl, length):
        cnt = 0
        opp = 3 - pl
        for i in range(ROWS):
            for j in range(COLS):
                w = [board.grid[i][(j + k) % COLS] for k in range(4)]
                if w.count(pl) == length and w.count(opp) == 0 and w.count(0) == 4 - length:
                    cnt += 1
        for j in range(COLS):
            for i in range(ROWS - 3):
                w = [board.grid[i + k][j] for k in range(4)]
                if w.count(pl) == length and w.count(opp) == 0 and w.count(0) == 4 - length:
                    cnt += 1
        for i in range(ROWS - 3):
            for j in range(COLS):
                w = [board.grid[i + k][(j + k) % COLS] for k in range(4)]
                if w.count(pl) == length and w.count(opp) == 0 and w.count(0) == 4 - length:
                    cnt += 1
        for i in range(3, ROWS):
            for j in range(COLS):
                w = [board.grid[i - k][(j + k) % COLS] for k in range(4)]
                if w.count(pl) == length and w.count(opp) == 0 and w.count(0) == 4 - length:
                    cnt += 1
        return cnt

    def shift_delta(self, board, mv):
        before = self.count_windows(board, self.player, 3)
        after  = self.count_windows(self.apply_move(board, mv, self.player), self.player, 3)
        return after - before

    def would_win_after(self, board, mv, pl):
        return self.apply_move(board, mv, pl).check_winner(pl)


class MonteCarloBot:

    def __init__(self, player_number, move_time_limit=7.0, epsilon=0.1):
        self.player_number = player_number
        self.move_time_limit = move_time_limit  # Time limit per move in seconds
        self.epsilon = epsilon                  # Tolerance for near-best moves

    def generate_moves(self, board):
        """
        Generate all possible moves as combinations of a drop and an optional shift.
        Each move is a tuple: (drop, shift), where:
          - drop: a valid column index.
          - shift: either None (no shift) or a tuple (row, direction)
                   (row is 0-indexed; direction: -1 for left, 1 for right).
        """
        moves = []
        valid_drops = board.get_valid_moves()
        for drop in valid_drops:
            # Option: No shift.
            moves.append((drop, None))
            # Options: For each row, consider a shift in both directions.
            for row in range(board.rows):
                for direction in [-1, 1]:
                    moves.append((drop, (row, direction)))
        return moves

    def get_best_move(self, board):
        start_time = time.time()
        candidates = self.generate_moves(board)
        # Initialise stats for each candidate
        stats = {move: [0.0, 0] for move in candidates}
        num_candidates = len(candidates)
        candidate_index = 0

        # Run round-robin playouts until time runs out.
        while time.time() - start_time < self.move_time_limit:
            move = candidates[candidate_index]
            candidate_index = (candidate_index + 1) % num_candidates
            score = self.evaluate_move(board, move)
            stats[move][0] += score
            stats[move][1] += 1

        # Compute average win rate for each candidate.
        best_rate = -1
        best_moves = []
        for move, (total, count) in stats.items():
            if count > 0:
                avg_rate = total / count
                if avg_rate > best_rate:
                    best_rate = avg_rate
                    best_moves = [move]
                elif abs(avg_rate - best_rate) < self.epsilon:
                    best_moves.append(move)
        return random.choice(best_moves) if best_moves else None

    def evaluate_move(self, board, move):
        """
        Apply the move to a copy of the board, then run one random playout.
        Returns 1.0 for a win, 0.5 for a draw, and 0.0 for a loss.
        """
        simulated_board = board.copy()
        drop, shift = move
        simulated_board.drop_piece(drop, self.player_number)
        if shift is not None:
            row, direction = shift
            simulated_board.shift_row(row, direction, verbose=False)
        return self.playout(simulated_board, self.get_opponent(self.player_number))

    def playout(self, board, current_player):
        """
        Run a random playout from the current board state until the game is over.
        Returns 1.0 if the final outcome is a win for self.player_number,
        0.0 if a loss, and 0.5 for a draw.
        """
        while not board.is_game_over():
            moves = self.generate_moves(board)
            if not moves:
                break  # In case no moves are available.
            move = random.choice(moves)
            drop, shift = move
            board.drop_piece(drop, current_player)
            if shift is not None:
                row, direction = shift
                board.shift_row(row, direction, verbose=False)
            current_player = self.get_opponent(current_player)
        winner = board.check_winner(self.player_number)
        if winner == self.player_number:
            return 1.0
        elif winner == "draw":
            return 0.5
        else:
            return 0.0

    def get_opponent(self, player):
        return 3 - player


class RandomBot:
    def __init__(self, player_number):
        self.player_number = player_number

    def get_best_move(self, board):
        moves = []
        valid_drops = board.get_valid_moves()
        for drop in valid_drops:
            # Option: No shift.
            moves.append((drop, None))
            # Options: For each row, choose a shift direction.
            for row in range(board.rows):
                for direction in [-1, 1]:
                    moves.append((drop, (row, direction)))
        return random.choice(moves) if moves else None

# Fixed Order Simulation
def run_simulation_fixed_order(bot_first, bot_second, num_simulations=10):
    from game import Board
    name1 = bot_first.__class__.__name__
    name2 = bot_second.__class__.__name__

    wins_first, wins_second, draws = 0, 0, 0
    total_steps_first, total_steps_second = 0, 0

    for i in range(num_simulations):
        board = Board()
        current_player = bot_first
        player_number = 1
        steps = 0

        while True:
            steps += 1
            move = current_player.get_best_move(board)
            if move is None:
                draws += 1
                break
            drop, shift = move
            board.drop_piece(drop, player_number)
            if shift is not None:
                row, direction = shift
                board.shift_row(row, direction, verbose=False)
            if board.check_winner(player_number):
                if player_number == 1:
                    wins_first += 1
                    total_steps_first += steps
                else:
                    wins_second += 1
                    total_steps_second += steps
                break

            current_player = bot_second if player_number == 1 else bot_first
            player_number = 3 - player_number

            if not board.get_valid_moves():
                draws += 1
                break

        print(f" Finished simulation {i + 1}/{num_simulations} for {name1} vs {name2}")

    avg_steps_first = total_steps_first / max(1, wins_first)
    avg_steps_second = total_steps_second / max(1, wins_second)
    return wins_first, wins_second, draws, avg_steps_first, avg_steps_second


# Simulate Matchups
def simulate_ab_matchups(num_simulations=10):
    bot_classes = {
        "AlphaBeta": AlphaBetaBot,
        "MonteCarlo": MonteCarloBot,
        "Random": RandomBot
    }

    results = {}

    # AlphaBeta going first vs others
    for opponent_name, opponent_cls in bot_classes.items():
        bot1 = AlphaBetaBot(player_number=1)
        bot2 = opponent_cls(player_number=2)
        key = ("AlphaBeta", opponent_name)
        print(f"\n AlphaBeta (first) vs {opponent_name} (second)")
        results[key] = run_simulation_fixed_order(bot1, bot2, num_simulations)

    # AlphaBeta going second vs others (except itself — reuse previous result)
    for opponent_name, opponent_cls in bot_classes.items():
        if opponent_name == "AlphaBeta":
            continue
        bot1 = opponent_cls(player_number=1)
        bot2 = AlphaBetaBot(player_number=2)
        key = (opponent_name, "AlphaBeta")
        print(f"\n {opponent_name} (first) vs AlphaBeta (second)")
        results[key] = run_simulation_fixed_order(bot1, bot2, num_simulations)

    return results


def aggregate_results(matchups, bot_name, role, num_simulations=10):
    total_wins = 0
    total_draws = 0
    total_games = 0
    total_steps = 0
    results = {}
    for (name1, name2), res in matchups.items():
        if role == "first" and name1 == bot_name:
            opp = name2
            wins = res[0]
            draws = res[2]
            avg_steps = res[3]
        elif role == "second" and name2 == bot_name:
            opp = name1
            wins = res[1]
            draws = res[2]
            avg_steps = res[4]
        else:
            continue
        losses = num_simulations - wins - draws
        results[opp] = (wins, draws, losses, avg_steps)
        total_wins += wins
        total_draws += draws
        total_games += num_simulations
        total_steps += avg_steps * wins
    overall_avg_steps = total_steps / total_wins if total_wins > 0 else 0
    win_pct = (total_wins / total_games) * 100 if total_games > 0 else 0
    overall_losses = total_games - total_wins - total_draws
    return results, total_wins, total_draws, overall_losses, win_pct, overall_avg_steps


# Performance Tracking
def track_performance():
    bot_classes = {
        "AlphaBeta": AlphaBetaBot,
        "MonteCarlo": MonteCarloBot,
        "Random": RandomBot
    }
    num_simulations = 10

    matchups = simulate_ab_matchups(num_simulations)

    header = f"{'Opponent':<15}{'Wins':<8}{'Draws':<8}{'Losses':<8}{'Win %':<10}{'Avg Steps (Win)':<15}"
    sep = "-" * 64

    # AlphaBeta going first
    results_first, total_wins_first, total_draws_first, total_losses_first, win_pct_first, avg_steps_first = aggregate_results(matchups, "AlphaBeta", "first", num_simulations)
    print(f"\n--- AlphaBeta Going First ---")
    print(header)
    print(sep)
    for opp, stats in results_first.items():
        wins, draws, losses, opp_avg_steps = stats
        print(f"{opp:<15}{wins:<8}{draws:<8}{losses:<8}{(wins/num_simulations*100):<10.1f}{opp_avg_steps:<15.1f}")
    print(f"{'Overall':<15}{total_wins_first:<8}{total_draws_first:<8}{total_losses_first:<8}{win_pct_first:<10.1f}{avg_steps_first:<15.1f}")

    # AlphaBeta going second
    results_second, total_wins_second, total_draws_second, total_losses_second, win_pct_second, avg_steps_second = aggregate_results(matchups, "AlphaBeta", "second", num_simulations)
    print(f"\n--- AlphaBeta Going Second ---")
    print(header)
    print(sep)
    for opp, stats in results_second.items():
        wins, draws, losses, opp_avg_steps = stats
        print(f"{opp:<15}{wins:<8}{draws:<8}{losses:<8}{(wins/num_simulations*100):<10.1f}{opp_avg_steps:<15.1f}")
    print(f"{'Overall':<15}{total_wins_second:<8}{total_draws_second:<8}{total_losses_second:<8}{win_pct_second:<10.1f}{avg_steps_second:<15.1f}")
    print("\n" + "=" * 64 + "\n")


if __name__ == "__main__":
    print("\n--- Starting Bot Performance Tracking ---\n")
    track_performance()