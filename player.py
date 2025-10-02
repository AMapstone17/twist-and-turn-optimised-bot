import random

class Player:
    def __init__(self, player_type):
        self.player_type = player_type  # 'human' or 'bot'

    def choose_shift(self):
        """For the bot to randomly choose whether to shift a row."""
        if self.player_type == 'bot':
            # The bot has a 50% chance to decide whether to shift a row
            return random.choice([True, False])
        return False  # Humans don't automatically choose to shift a row

    def choose_shift_direction(self):
        """The bot chooses whether to shift left or right."""
        return random.choice([-1, 1])  # -1 for left, 1 for right