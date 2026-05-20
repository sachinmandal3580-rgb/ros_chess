"""
Stockfish Player Node for ROS2 Jazzy

Subscribes to board state, calls GetBestMove service, and publishes
the chosen ChessMove. Analogous to chess_manager/stockfish_player.launch
in the original ROS1 MOGI-ROS/ROS_Chess project.
"""

import rclpy
from rclpy.node import Node
from rclpy.callback_groups import ReentrantCallbackGroup
from rcl_interfaces.msg import ParameterDescriptor

from chess_msgs.msg import BoardState, ChessMove
from chess_msgs.srv import GetBestMove

import chess


class StockfishPlayerNode(Node):
    """AI chess player using Stockfish engine via service call."""

    def __init__(self):
        super().__init__('stockfish_player')
        self.cb_group = ReentrantCallbackGroup()

        # Parameters
        self.declare_parameter(
            'side', 'b',
            ParameterDescriptor(description='Side to play: "w" or "b"'))
        self.declare_parameter(
            'skill_level', 20,
            ParameterDescriptor(description='Stockfish skill level 0-20'))
        self.declare_parameter(
            'depth', 20,
            ParameterDescriptor(description='Search depth'))
        self.declare_parameter(
            'time_ms', 0,
            ParameterDescriptor(description='Time limit in ms (0=use depth)'))

        self.side = self.get_parameter('side').value
        self.skill = self.get_parameter('skill_level').value
        self.depth = self.get_parameter('depth').value
        self.time_ms = self.get_parameter('time_ms').value

        self.waiting_for_response = False

        # Service client
        self.best_move_client = self.create_client(
            GetBestMove, 'chess/get_best_move',
            callback_group=self.cb_group)

        # Subscriber - listen for board state updates
        self.board_sub = self.create_subscription(
            BoardState, 'chess/board_state',
            self.board_state_callback, 10,
            callback_group=self.cb_group)

        # Publisher - publish our chosen move
        self.move_pub = self.create_publisher(
            ChessMove, 'chess/ai_move', 10)

        self.get_logger().info(
            f'Stockfish player ready. Side: {self.side}, '
            f'skill: {self.skill}, depth: {self.depth}')

    def board_state_callback(self, msg: BoardState):
        """React to board state changes - compute move if it's our turn."""
        if msg.is_game_over:
            self.get_logger().info(f'Game over: {msg.result}')
            return

        if msg.side_to_move != self.side:
            return  # Not our turn

        if self.waiting_for_response:
            return  # Already computing

        self.get_logger().info(
            f'Our turn ({self.side}). FEN: {msg.fen[:50]}...')
        self.waiting_for_response = True
        self._request_best_move(msg.fen)

    def _request_best_move(self, fen: str):
        """Call the Stockfish service asynchronously."""
        if not self.best_move_client.wait_for_service(timeout_sec=5.0):
            self.get_logger().error('GetBestMove service not available!')
            self.waiting_for_response = False
            return

        request = GetBestMove.Request()
        request.fen = fen
        request.depth = self.depth
        request.time_ms = self.time_ms
        request.skill_level = self.skill

        future = self.best_move_client.call_async(request)
        future.add_done_callback(
            lambda f: self._best_move_response(f, fen))

    def _best_move_response(self, future, fen: str):
        """Handle the Stockfish service response."""
        self.waiting_for_response = False

        try:
            result = future.result()
            if not result.success:
                self.get_logger().warn(f'Stockfish failed: {result.message}')
                return

            uci_move = result.best_move
            self.get_logger().info(
                f'Stockfish suggests: {uci_move} '
                f'(eval: {result.eval_type} {result.evaluation})')

            # Parse the UCI move and build ChessMove message
            board = chess.Board(fen)
            move = chess.Move.from_uci(uci_move)

            chess_move = ChessMove()
            chess_move.from_square = chess.square_name(move.from_square)
            chess_move.to_square = chess.square_name(move.to_square)

            # Check for special moves
            chess_move.is_capture = board.is_capture(move)
            chess_move.is_en_passant = board.is_en_passant(move)

            if board.is_castling(move):
                chess_move.is_castling = True
                # Determine rook squares
                if move.to_square > move.from_square:
                    # Kingside castling
                    rank = chess.square_rank(move.from_square)
                    chess_move.castling_rook_from = chess.square_name(
                        chess.square(7, rank))
                    chess_move.castling_rook_to = chess.square_name(
                        chess.square(5, rank))
                else:
                    # Queenside castling
                    rank = chess.square_rank(move.from_square)
                    chess_move.castling_rook_from = chess.square_name(
                        chess.square(0, rank))
                    chess_move.castling_rook_to = chess.square_name(
                        chess.square(3, rank))

            if move.promotion:
                chess_move.promotion = chess.piece_symbol(move.promotion)

            if chess_move.is_en_passant:
                # Captured pawn is on the same file as to_square,
                # same rank as from_square
                cap_file = chess.square_file(move.to_square)
                cap_rank = chess.square_rank(move.from_square)
                chess_move.captured_square = chess.square_name(
                    chess.square(cap_file, cap_rank))
            elif chess_move.is_capture:
                chess_move.captured_square = chess_move.to_square

            self.move_pub.publish(chess_move)
            self.get_logger().info(
                f'Published AI move: {chess_move.from_square} -> '
                f'{chess_move.to_square}')

        except Exception as e:
            self.get_logger().error(f'Error processing Stockfish response: {e}')


def main(args=None):
    rclpy.init(args=args)
    node = StockfishPlayerNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
