import io
import os
import random
import tempfile
from datetime import date

# from io import BytesIO
# Import the chess library
import chess
import chess.engine
import chess.pgn
import chess.polyglot
import chess.svg
import telebot
from dotenv import load_dotenv
from telebot import types

# taken from https://github.com/dn1z/pgn2gif
import pgn2gif.pgn2gif
from Engines.andoma.movegeneration import next_move as andoma_gen
from Engines.sunfish import sunfish_uci
from Engines.sunfish.tools import uci
from fenToImage import fenToImage, loadPiecesFolder
from storage import Game, make_store

# Token is stored locally for security reasons
# Read the entire contents of the file as a string
# with open("token.txt", "r") as file:
#     # Read the entire contents of the file as a string
#     TOKEN = file.read().strip()

# TOKEN is stored as a environment variable
# TOKEN = os.environ["BOT_TOKEN"]

project_folder = os.path.expanduser(".")  # adjust as appropriate
load_dotenv(os.path.join(project_folder, ".env"))
TOKEN = os.getenv("BOT_TOKEN")

# threaded=False: handlers must finish before a webhook request returns
bot = telebot.TeleBot(TOKEN, threaded=False)

# Each chat's game is loaded from and saved to persistent storage
store = make_store()

NO_GAME_TEXT = "No game yet. Send /start to begin."

color_keyboard = types.InlineKeyboardMarkup()
white_button = types.InlineKeyboardButton("White", callback_data="color_white")
black_button = types.InlineKeyboardButton("Black", callback_data="color_black")
random_button = types.InlineKeyboardButton(
    "Random", callback_data="color_random"
)
color_keyboard.add(white_button, black_button, random_button)

engine_keyboard = types.InlineKeyboardMarkup()
# stockfish_engine_button = types.InlineKeyboardButton(
#     "Stockfish", callback_data="engine_stockfish"
# )
random_engine_button = types.InlineKeyboardButton(
    "Random", callback_data="engine_random"
)
andoma_engine_button = types.InlineKeyboardButton(
    "Andoma", callback_data="engine_andoma"
)
sunfish_engine_button = types.InlineKeyboardButton(
    "Sunfish", callback_data="engine_sunfish"
)

engine_keyboard.add(
    sunfish_engine_button, andoma_engine_button, random_engine_button
)

# Initiate engine
# TODO - can we put this somehow in a function?
# engine_path = "Engines/stockfish_8_x64"
# engine_path = "Engines/stockfish_14_x64"
# engine_path = "Engines/stockfish-ubuntu-x86-64-modern"
# engine_path = "Engines/stockfish-macos-x86-64-modern"
# os.chmod(engine_path, stat.S_IRUSR | stat.S_IXUSR)
# engine = chess.engine.SimpleEngine.popen_uci(engine_path)

# diff = 1
# engine.configure({"Skill Level": diff})


def load_game_or_prompt(cid: int) -> Game | None:
    """Return the chat's game, or tell the user to /start and return None."""
    game = store.load(cid)
    if game is None:
        bot.send_message(cid, NO_GAME_TEXT)
    return game


# Define a handler for the /help command
@bot.message_handler(commands=["help"])
def show_help(message):
    # Define a dictionary of all the available commands and their descriptions
    commands = {
        "/start": "Start a new game",
        "/help": "Show all the available commands",
        "/resign": "Resign",
        "/random": "Bot will make random moves",
        "/andoma": "Play against Andoma engine",
        "/sunfish": "Play against Sunfish engine",
        # "/stockfish": "Play against Stockfish engine (add a number [0-20] to limit its strength",
        "/show": "Show the board",
        "/moves": "Show a list of legal moves",
        "/gif": "Get a GIF of your game",
        "/pgn": "Show game in PGN format",
        "/fen": "Print a FEN representation of the board",
    }

    # Create a list of all the available commands in the format "command - description"
    help_text = [
        f"{command} - {description}"
        for command, description in commands.items()
    ]

    # Join the list of commands into a single string and send it as a message
    bot.send_message(
        message.chat.id,
        "Simply write the moves you wish to play and wait for the bot's move.",
    )
    bot.send_message(message.chat.id, "Here are some additional commands")
    bot.send_message(message.chat.id, "\n".join(help_text))


def is_a_draw(board):
    message = ""
    isdraw = False
    if board.is_stalemate():
        message = "Stalemate"
        isdraw = True
    elif board.is_insufficient_material():
        message = "Insufficient Material"
        isdraw = True
    elif board.can_claim_fifty_moves():
        message = "Fifty Moves Rule"
        isdraw = True
    elif board.can_claim_threefold_repetition():
        message = "Threefold Repetition"
        isdraw = True

    return isdraw, message


@bot.message_handler(commands=["start"])
def start_game(message):
    cid = message.chat.id
    # bot.send_message(message.chat.id, board.fen())
    bot.send_message(message.chat.id, "Hi! Lets begin")
    game = store.load(cid) or Game()

    game.board = chess.Board()
    game.count = 0
    game.pgn = ""
    game.ended = False
    game.turn = chess.WHITE

    game.n_games += 1
    store.save(cid, game)

    bot.send_message(
        message.chat.id, "Please select engine:", reply_markup=engine_keyboard
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("color"))
def handle_color_callback(call):
    cid = call.message.chat.id
    game = load_game_or_prompt(cid)
    if game is None:
        return
    chosen_color = call.data.split("_")[-1]
    chosen_color_bool = string_color_to_bool_color(chosen_color)
    game.color = chosen_color_bool
    if chosen_color_bool == chess.WHITE:
        bot.send_message(cid, "You will be playing white")
    else:
        bot.send_message(cid, "You will be playing black")
        bot_makes_a_move(cid, game)
    store.save(cid, game)


@bot.callback_query_handler(func=lambda call: call.data.startswith("engine"))
def handle_engine_callback(call):
    cid = call.message.chat.id
    game = load_game_or_prompt(cid)
    if game is None:
        return
    chosen_engine = call.data.split("_")[-1]
    # TODO: do we need this? Maybe convert to a proper log
    print(chosen_engine)
    game.engine = chosen_engine
    store.save(cid, game)
    bot.send_message(
        cid,
        f"You will be playing against the {chosen_engine} Bot",
    )

    bot.send_message(
        cid,
        "Please select your color:",
        reply_markup=color_keyboard,
    )


def bot_makes_a_move(cid: int, game: Game) -> None:
    move = random.choice(list(game.board.legal_moves))
    if game.engine == "andoma":
        move = andoma_gen(depth=4, board=game.board, debug=False)
    elif game.engine == "sunfish":
        position = uci.from_fen(*game.board.fen().split())
        current_hist = (
            [position]
            if uci.get_color(position) == uci.WHITE
            else [position.rotate(), position]
        )
        total_time = random.randint(10, 60)
        _, uci_move_str = sunfish_uci.generate_move(current_hist, total_time)
        move = chess.Move.from_uci(uci_move_str)
    # TODO: Convert prints to a log
    print(f"{move = }")
    # toss a coin to decide if the bot will pick a book move or not
    # TODO: maybe make this more flexible somehow
    coin = random.randint(0, 1)
    # no need to look for a book move after move 15
    if game.count < 15 and coin == 1:
        print("book move")
        with chess.polyglot.open_reader("book.bin") as reader:
            try:
                move = reader.weighted_choice(game.board).move
            except IndexError:
                print("No book moves aveliable")
    print(f"{move = }")

    move_san = game.board.san(move)
    game.board.push(move)
    if game.turn == chess.WHITE:
        game.count = game.count + 1
        game.pgn = game.pgn + "\n" + str(game.count) + ". " + move_san
    else:
        game.pgn = game.pgn + " " + move_san
    bot.send_message(cid, str(move_san))
    check_draw, draw_type = is_a_draw(game.board)
    if check_draw:
        bot.send_message(cid, f"Draw: {draw_type}")
        game.pgn = game.pgn + " { The game is a draw. } 1/2-1/2"
        game.ended = True
        return
    if game.board.is_checkmate():
        bot.send_message(cid, "Game Over - You lost")
        result = "0-1"[:: (2 * game.color - 1)]
        game.pgn = (
            game.pgn
            + " { "
            + bool_color_to_string(game.color)
            + "  wins by checkmate. } "
            + result
        )
        game.ended = True
        return
    game.turn = not game.turn


def string_color_to_bool_color(color_s):
    if color_s == "white":
        return True
    elif color_s == "black":
        return False
    else:
        return bool(random.randint(0, 1))


def bool_color_to_string(color_b):
    if color_b:
        return "white"
    else:
        return "black"


# @bot.message_handler(commands=["stockfish"])
# def stockfish(message):
#     cid = message.chat.id
#     try:
#         diff = int(message.text.split()[1])
#     except:
#         diff = 20
#     games[cid]["Engine"] = "stockfish"
#     bot.send_message(message.chat.id, f"Stockfish Level {diff} activated")
#     engine.configure({"Skill Level": diff})


@bot.message_handler(commands=["andoma"])
def andoma(message):
    cid = message.chat.id
    game = load_game_or_prompt(cid)
    if game is None:
        return
    game.engine = "andoma"
    store.save(cid, game)
    bot.send_message(message.chat.id, "Andome activated")


@bot.message_handler(commands=["sunfish"])
def sunfish(message):
    cid = message.chat.id
    game = load_game_or_prompt(cid)
    if game is None:
        return
    game.engine = "sunfish"
    store.save(cid, game)
    bot.send_message(message.chat.id, "Sunfish activated")


@bot.message_handler(commands=["random"])
def random_mode(message):
    cid = message.chat.id
    game = load_game_or_prompt(cid)
    if game is None:
        return
    game.engine = "random"
    store.save(cid, game)
    bot.send_message(message.chat.id, "Random move activated")


@bot.message_handler(commands=["fen"])
def fen(message):
    cid = message.chat.id
    game = load_game_or_prompt(cid)
    if game is None:
        return
    # Send the board to the user
    bot.send_message(message.chat.id, game.board.fen())


@bot.message_handler(commands=["moves"])
def legal_moves(message):
    # Send the list of legal moves
    cid = message.chat.id
    game = load_game_or_prompt(cid)
    if game is None:
        return
    moves_in_uci = list(game.board.legal_moves)
    moves_in_san = [game.board.san(move) for move in moves_in_uci]
    bot.send_message(message.chat.id, " ".join(moves_in_san))


def finalize_pgn(pgn_str, player_color, engine_name):
    final_pgn = pgn_str + "\n\n"
    # print(final_pgn)
    game_pgn = chess.pgn.read_game(io.StringIO(final_pgn))
    # print(type(game_pgn))
    # print(game_pgn)
    game_pgn.headers["Event"] = "Blind-chess match"
    game_pgn.headers["Site"] = "Telegram"

    if player_color == chess.WHITE:
        game_pgn.headers["White"] = "Me"
        game_pgn.headers["Black"] = f"Telegram {engine_name} Bot"
    else:
        game_pgn.headers["White"] = f"Telegram {engine_name} Bot"
        game_pgn.headers["Black"] = "Me"

    game_pgn.headers["Date"] = date.today()
    return game_pgn


@bot.message_handler(commands=["pgn"])
def pgn(message):
    cid = message.chat.id
    game = load_game_or_prompt(cid)
    if game is None:
        return
    # Send the pgn to the user
    bot.send_message(
        message.chat.id,
        finalize_pgn(game.pgn, game.color, game.engine),
    )


def is_ambigious(move: str, board: chess.Board) -> list[str]:
    moves_in_uci = list(board.legal_moves)
    moves_in_san = [board.san(move) for move in moves_in_uci]
    if len(move) == 2:
        possible_intended_moves = [
            m for m in moves_in_san if move.lower() == m
        ]
    else:
        possible_intended_moves = [
            m for m in moves_in_san if move == m[0] + m[-2:]
        ]
    return possible_intended_moves


@bot.message_handler(func=lambda message: not message.text.startswith("/"))
def make_move(message):
    # Parse the move from the message
    move = message.text  # [6:]
    cid = message.chat.id
    game = load_game_or_prompt(cid)
    if game is None:
        return
    # Make the move on the board
    try:
        if not game.ended:
            game.board.push_san(move)
        else:  # If user played a move without first pushing /start
            game = Game(n_games=game.n_games + 1)
            game.board.push_san(move)
    except ValueError:
        possible_moves = is_ambigious(move, game.board)
        if possible_moves == []:
            bot.send_message(message.chat.id, f"{move} is not a legal move.")
        else:
            bot.send_message(
                message.chat.id,
                f"{move} is not a legal move, did you mean: {' or '.join(possible_moves)}",
            )
        return

    if game.turn == chess.WHITE:
        game.count = game.count + 1
        game.pgn = game.pgn + "\n" + str(game.count) + ". " + move
    else:
        game.pgn = game.pgn + " " + move

    check_draw, draw_type = is_a_draw(game.board)
    if check_draw:
        bot.send_message(message.chat.id, f"Draw: {draw_type}")
        game.pgn = game.pgn + " { The game is a draw. } 1/2-1/2"
        game.ended = True
        store.save(cid, game)
        return

    if game.board.is_checkmate():
        bot.send_message(message.chat.id, "Game Over - You won!")
        result = "1-0"[:: (2 * game.color - 1)]
        game.pgn = (
            game.pgn
            + " { "
            + bool_color_to_string(game.color)
            + " wins by checkmate. } "
            + result
        )
        game.ended = True
        store.save(cid, game)
        return

    game.turn = not game.turn
    bot_makes_a_move(cid, game)
    store.save(cid, game)


@bot.message_handler(commands=["show"])
def show_board(message):
    cid = message.chat.id
    game = load_game_or_prompt(cid)
    if game is None:
        return

    # If the graphics is making problem use the following line as a temporary substitute
    # bot.send_message(message.chat.id, game.board)

    board_image_PIL = fenToImage(
        fen=game.board.fen(),
        darkColor="#D18B47",
        lightColor="#FFCE9E",
        squarelength=40,
        pieceSet=loadPiecesFolder("./staunty"),
        flipped=not game.color,
    )

    # board_image_PIL.save()
    bot.send_photo(message.chat.id, photo=board_image_PIL)


@bot.message_handler(commands=["resign"])
def resign(message):
    cid = message.chat.id
    game = load_game_or_prompt(cid)
    if game is None:
        return
    bot.send_message(message.chat.id, "Too bad")
    result = "0-1"[:: (2 * game.color - 1)]
    game.pgn = (
        game.pgn
        + " { "
        + bool_color_to_string(game.color)
        + " resigns. } "
        + result
    )
    game.ended = True
    store.save(cid, game)


@bot.message_handler(commands=["gif"])
def gif(message):
    cid = message.chat.id
    game = load_game_or_prompt(cid)
    if game is None:
        return
    game_pgn_str = str(finalize_pgn(game.pgn, game.color, game.engine))
    # Write to a temp dir: the working directory is read-only on Lambda
    with tempfile.TemporaryDirectory() as tmp:
        pgn_path = os.path.join(tmp, "game.pgn")
        gif_path = os.path.join(tmp, "game.gif")
        with open(pgn_path, "w") as f:
            f.write(game_pgn_str)
        creator = pgn2gif.PgnToGifCreator(
            reverse=not game.color,
            duration=1,
            ws_color="#B58962",
            bs_color="#F1D9B5",
        )
        creator.create_gif(pgn_path, out_path=gif_path)
        gif_data = telebot.types.InputFile(gif_path)

        # Send the gif to the user
        bot.send_animation(message.chat.id, gif_data, width=240, height=240)


if __name__ == "__main__":
    # Local mode: poll Telegram instead of receiving webhooks
    bot.remove_webhook()
    bot.infinity_polling()
