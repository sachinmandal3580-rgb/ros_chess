# Chessboard state message
string fen                    # FEN string of current position
string[] board_squares        # 64 squares a1-h8, piece letter or empty
string last_move_uci          # last move in UCI format e.g. "e2e4"
string side_to_move           # "w" or "b"
bool is_check
bool is_checkmate
bool is_stalemate
bool is_game_over
string result                 # "1-0", "0-1", "1/2-1/2", or "*"
