<h1 align="center">Blind-Chess Bot</h1>
<div align="center" id="logo">
    <img src="./Graphics/chess_logo.jpeg" width="200", height="200">
</div>

<p align="center">
    <a href="https://www.gnu.org/licenses/gpl-3.0">
      <img alt="License: GPL v3" src="https://img.shields.io/badge/License-GPLv3-blue.svg">
    </a>
    <a href="https://github.com/menisadi/ChessBot/pulse">
      <img alt="GitHub last commit" src="https://img.shields.io/github/last-commit/menisadi/ChessBot">
    </a>
</p>


A chat bot that allows users to play chess via a messaging platform.


## Requirements

- Python 3.13+
- [uv](https://docs.astral.sh/uv/)
- [pyTelegramBotAPI - A simple, but extensible Python implementation for the Telegram Bot API](https://github.com/eternnoir/pyTelegramBotAPI)
- [python-chess: a chess library for Python](https://github.com/niklasf/python-chess)
- [pgn2gif](https://github.com/dn1z/pgn2gif)

## Running the bot locally

1. Create a bot and obtain its API token by talking to the [Bot Father](https://telegram.me/botfather) on Telegram.
2. Clone the repository and navigate to the directory:
    ```
    git clone https://github.com/menisadi/ChessBot.git
    cd ChessBot
    ```
3. Install dependencies: `uv sync`
4. Create a `.env` file containing your API token: `BOT_TOKEN=<your token>`
5. Run the bot: `uv run bot.py`

Locally, games are saved to `games.json`. Running locally removes any webhook, so if the bot is deployed, run `set_webhook.py` again afterwards (see below).

## Deploying to AWS Lambda

In the cloud, the bot runs only when Telegram sends it a message (a webhook), and games are saved in DynamoDB. At a few games a week this stays within the free tier.

Requirements: the [AWS CLI](https://aws.amazon.com/cli/) with credentials configured, [AWS SAM CLI](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html) (`brew install aws-sam-cli`) and Docker.

1. Generate a webhook secret and add it to `.env` next to `BOT_TOKEN`:
    ```
    echo "WEBHOOK_SECRET=$(openssl rand -hex 32)" >> .env
    ```
2. Build and deploy (the first time, `--guided` asks for the stack name, region, `BotToken` and `WebhookSecret`, and saves the answers to `samconfig.toml`):
    ```
    sam build
    sam deploy --guided --resolve-image-repos
    ```
3. Point Telegram at the `WebhookUrl` printed in the stack outputs:
    ```
    uv run set_webhook.py <WebhookUrl>
    ```

After a code change, run `sam build && sam deploy`. Logs are in CloudWatch: `sam logs --stack-name <stack> --tail`.

## Usage

1. Start a conversation with the bot and use the following commands to play chess:
- `/start` - start a new game (then pick an engine - Sunfish, Andoma or Random - and your color)
- `<move>` - make a move on the chess board (in standard algebraic notation e.g. `e4`, `Nxe4`, `a8=Q`)
- `/help` - show all the available commands
- `/moves` - show a list of legal moves
- `/resign` - resign from the current game
- `/sunfish` - switch to the Sunfish engine
- `/andoma` - switch to the Andoma engine
- `/random` - bot will make random moves
- `/show` - show the board
- `/pgn` - print the entire game in PGN format
- `/fen` - print a FEN representation of the board
- `/gif` - get a GIF of your game

## Notes

- The bot supports one game at a time per user
- The bot targets Python 3.13 (see `.python-version`).

## License

This project is licensed under GNU GPL v3 License - see the [LICENSE](LICENSE) file for details.  

<img src="Graphics/gplv3.png" alt="drawing" width="80"/>

