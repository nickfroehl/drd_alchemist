"""Run the recipe CLI; Python callers can use alchemy_core.brew directly."""
from alchemy_core.brew import DuplicateIngredientError, Player, brew
from alchemy_core.cli.brew import main

__all__ = ['DuplicateIngredientError', 'Player', 'brew']

if __name__ == '__main__':
    main()
