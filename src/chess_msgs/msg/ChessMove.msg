# Chess move message
string from_square    # e.g. "e2"
string to_square      # e.g. "e4"
string promotion      # e.g. "q" for queen, empty if none
bool is_capture       # whether this move captures a piece
bool is_castling      # whether this is a castling move
string castling_rook_from  # rook source for castling
string castling_rook_to    # rook destination for castling
bool is_en_passant    # en passant capture
string captured_square # square of captured piece (differs from to_square in en passant)
