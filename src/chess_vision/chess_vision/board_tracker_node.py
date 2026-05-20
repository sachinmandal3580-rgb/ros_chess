"""
Board Change Tracker for ROS2 Jazzy

Monitors board detections over time to identify when the human player
has made a move. Compares consecutive board states and publishes
detected human moves.

Replaces split_and_track from the original mogi_chess_ros_framework.
"""

import rclpy
from rclpy.node import Node
from rcl_interfaces.msg import ParameterDescriptor

from chess_msgs.msg import BoardDetection, BoardState, ChessMove
from std_msgs.msg import String

import chess


class BoardTrackerNode(Node):
    """Tracks board changes to detect human moves."""

    def __init__(self):
        super().__init__('board_tracker_node')

        self.declare_parameter(
            'stability_frames', 3,
            ParameterDescriptor(
                description='Number of consistent frames before accepting'))
        self.declare_parameter(
            'human_side', 'w',
            ParameterDescriptor(description='Side the human plays'))

        self.stability_req = self.get_parameter('stability_frames').value
        self.human_side = self.get_parameter('human_side').value

        # State tracking
        self.last_known_fen = chess.STARTING_FEN
        self.board = chess.Board()
        self.stable_count = 0
        self.last_detected_state = None
        self.waiting_for_human = False

        # ROS2 interfaces
        self.detection_sub = self.create_subscription(
            BoardDetection, 'chess/board_detection',
            self.detection_callback, 10)

        self.board_state_sub = self.create_subscription(
            BoardState, 'chess/board_state',
            self.board_state_callback, 10)

        self.human_move_pub = self.create_publisher(
            ChessMove, 'chess/human_move', 10)

        self.status_pub = self.create_publisher(
            String, 'chess/tracker_status', 10)

        self.get_logger().info('Board tracker ready. Waiting for detections...')

    def board_state_callback(self, msg: BoardState):
        """Update internal board state from the game manager."""
        self.last_known_fen = msg.fen
        self.board = chess.Board(msg.fen)
        side = msg.side_to_move
        self.waiting_for_human = (side == self.human_side)

        if self.waiting_for_human:
            status = String()
            status.data = 'waiting_for_human_move'
            self.status_pub.publish(status)

    def detection_callback(self, msg: BoardDetection):
        """Process board detection to find human moves."""
        if not self.waiting_for_human:
            return

        # Convert detection to occupancy map
        current_state = {}
        for det in msg.detections:
            current_state[det.square] = det.piece_type

        # Check if this matches the last detected state (stability check)
        if self._states_match(current_state, self.last_detected_state):
            self.stable_count += 1
        else:
            self.stable_count = 0
            self.last_detected_state = current_state

        if self.stable_count < self.stability_req:
            return

        # State is stable - try to find what changed
        move = self._detect_move_from_change(current_state)
        if move is not None:
            self.get_logger().info(
                f'Human move detected: {move.from_square} -> {move.to_square}')
            self.human_move_pub.publish(move)
            self.waiting_for_human = False
            self.stable_count = 0

    def _states_match(self, state1, state2):
        """Check if two occupancy states are equivalent."""
        if state1 is None or state2 is None:
            return False
        for sq in state1:
            if state1.get(sq) != state2.get(sq):
                return False
        return True

    def _detect_move_from_change(self, current_state: dict):
        """
        Compare current vision state against known board state
        to determine what move was played.
        """
        # Find squares that changed
        emptied = []   # squares that had a piece, now empty
        filled = []    # squares that were empty, now have piece
        changed = []   # squares where piece color changed

        for sq_name in current_state:
            file_idx = ord(sq_name[0]) - ord('a')
            rank_idx = int(sq_name[1]) - 1
            sq = chess.square(file_idx, rank_idx)

            had_piece = self.board.piece_at(sq) is not None
            now_has = current_state[sq_name] not in ('empty', '')

            was_white = False
            if self.board.piece_at(sq):
                was_white = self.board.piece_at(sq).color == chess.WHITE
            now_white = 'white' in current_state.get(sq_name, '')

            if had_piece and not now_has:
                emptied.append(sq_name)
            elif not had_piece and now_has:
                filled.append(sq_name)
            elif had_piece and now_has:
                if was_white != now_white:
                    changed.append(sq_name)

        # Try to match against legal moves
        for legal_move in self.board.legal_moves:
            from_sq = chess.square_name(legal_move.from_square)
            to_sq = chess.square_name(legal_move.to_square)

            # Normal move: from_square emptied, to_square filled/changed
            if from_sq in emptied and (to_sq in filled or to_sq in changed):
                move = ChessMove()
                move.from_square = from_sq
                move.to_square = to_sq
                move.is_capture = self.board.is_capture(legal_move)
                move.is_castling = self.board.is_castling(legal_move)
                move.is_en_passant = self.board.is_en_passant(legal_move)

                if move.is_capture:
                    move.captured_square = to_sq
                if move.is_en_passant:
                    cap_file = chess.square_file(legal_move.to_square)
                    cap_rank = chess.square_rank(legal_move.from_square)
                    move.captured_square = chess.square_name(
                        chess.square(cap_file, cap_rank))

                if legal_move.promotion:
                    move.promotion = chess.piece_symbol(legal_move.promotion)

                if move.is_castling:
                    if legal_move.to_square > legal_move.from_square:
                        rank = chess.square_rank(legal_move.from_square)
                        move.castling_rook_from = chess.square_name(
                            chess.square(7, rank))
                        move.castling_rook_to = chess.square_name(
                            chess.square(5, rank))
                    else:
                        rank = chess.square_rank(legal_move.from_square)
                        move.castling_rook_from = chess.square_name(
                            chess.square(0, rank))
                        move.castling_rook_to = chess.square_name(
                            chess.square(3, rank))

                return move

        self.get_logger().debug(
            f'No matching legal move found. '
            f'Emptied: {emptied}, Filled: {filled}, Changed: {changed}')
        return None


def main(args=None):
    rclpy.init(args=args)
    node = BoardTrackerNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
