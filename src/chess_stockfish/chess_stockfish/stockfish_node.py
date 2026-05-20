"""
Stockfish AI Node for ROS2 Jazzy

Wraps the Stockfish chess engine via the `stockfish` Python package
and exposes a GetBestMove service. Also publishes board state after
each computed move.

Ported from MOGI-ROS/ROS_Chess (ROS1 Noetic) to ROS2 Jazzy.
"""

import rclpy
from rclpy.node import Node
from rcl_interfaces.msg import ParameterDescriptor

from chess_msgs.srv import GetBestMove
from chess_msgs.msg import BoardState

import chess
from stockfish import Stockfish


class StockfishNode(Node):
    """ROS2 node wrapping Stockfish chess engine."""

    def __init__(self):
        super().__init__('stockfish_node')

        # --- Parameters ---
        self.declare_parameter(
            'stockfish_path', '/usr/games/stockfish',
            ParameterDescriptor(description='Path to Stockfish binary'))
        self.declare_parameter(
            'default_depth', 20,
            ParameterDescriptor(description='Default search depth'))
        self.declare_parameter(
            'default_skill_level', 20,
            ParameterDescriptor(description='Stockfish skill level 0-20'))
        self.declare_parameter(
            'threads', 2,
            ParameterDescriptor(description='Number of CPU threads'))
        self.declare_parameter(
            'hash_mb', 128,
            ParameterDescriptor(description='Hash table size in MB'))

        sf_path = self.get_parameter('stockfish_path').value
        depth = self.get_parameter('default_depth').value
        skill = self.get_parameter('default_skill_level').value
        threads = self.get_parameter('threads').value
        hash_mb = self.get_parameter('hash_mb').value

        # --- Initialize Stockfish engine ---
        try:
            self.engine = Stockfish(
                path=sf_path,
                depth=depth,
                parameters={
                    'Threads': threads,
                    'Hash': hash_mb,
                    'Skill Level': skill,
                }
            )
            self.get_logger().info(
                f'Stockfish engine initialized: {sf_path} '
                f'(depth={depth}, skill={skill})')
        except Exception as e:
            self.get_logger().error(f'Failed to initialize Stockfish: {e}')
            self.engine = None

        # Internal python-chess board for validation
        self.board = chess.Board()

        # --- ROS2 interfaces ---
        self.best_move_srv = self.create_service(
            GetBestMove, 'chess/get_best_move', self.get_best_move_callback)

        self.board_state_pub = self.create_publisher(
            BoardState, 'chess/board_state', 10)

        self.get_logger().info('Stockfish node ready. Service: chess/get_best_move')

    def get_best_move_callback(self, request, response):
        """Handle GetBestMove service calls."""
        if self.engine is None:
            response.success = False
            response.message = 'Stockfish engine not initialized'
            return response

        try:
            fen = request.fen
            depth = request.depth if request.depth > 0 else self.get_parameter('default_depth').value
            skill = request.skill_level if 0 <= request.skill_level <= 20 else self.get_parameter('default_skill_level').value

            # Validate FEN
            if not self.engine.is_fen_valid(fen):
                response.success = False
                response.message = f'Invalid FEN: {fen}'
                return response

            # Configure engine for this request
            self.engine.update_engine_parameters({'Skill Level': skill})
            self.engine.set_fen_position(fen)
            self.engine.set_depth(depth)

            # Get best move
            if request.time_ms > 0:
                best_move = self.engine.get_best_move_time(request.time_ms)
            else:
                best_move = self.engine.get_best_move()

            if best_move is None:
                response.success = False
                response.message = 'No legal moves available (game over?)'
                return response

            # Get evaluation
            evaluation = self.engine.get_evaluation()
            if evaluation['type'] == 'cp':
                response.evaluation = evaluation['value']
                response.eval_type = 'cp'
            elif evaluation['type'] == 'mate':
                response.evaluation = evaluation['value']
                response.eval_type = 'mate'

            response.best_move = best_move
            response.success = True
            response.message = f'Best move: {best_move} (eval: {evaluation})'

            # Also try to get ponder move
            try:
                top_moves = self.engine.get_top_moves(2)
                if len(top_moves) > 1:
                    response.ponder_move = top_moves[1].get('Move', '')
            except Exception:
                response.ponder_move = ''

            self.get_logger().info(
                f'FEN: {fen[:40]}... -> Best: {best_move} '
                f'Eval: {evaluation}')

            # Publish updated board state
            self._publish_board_state(fen, best_move)

        except Exception as e:
            response.success = False
            response.message = f'Stockfish error: {str(e)}'
            self.get_logger().error(f'Stockfish error: {e}')

        return response

    def _publish_board_state(self, fen: str, last_move: str):
        """Publish current board state after a move."""
        try:
            board = chess.Board(fen)
            move = chess.Move.from_uci(last_move)
            if move in board.legal_moves:
                board.push(move)

            msg = BoardState()
            msg.fen = board.fen()
            msg.last_move_uci = last_move
            msg.side_to_move = 'w' if board.turn == chess.WHITE else 'b'
            msg.is_check = board.is_check()
            msg.is_checkmate = board.is_checkmate()
            msg.is_stalemate = board.is_stalemate()
            msg.is_game_over = board.is_game_over()

            if board.is_game_over():
                result = board.result()
                msg.result = result
            else:
                msg.result = '*'

            # Fill board_squares (a1..h8)
            squares = []
            for rank in range(8):        # 0=rank1 .. 7=rank8
                for file in range(8):    # 0=a .. 7=h
                    sq = chess.square(file, rank)
                    piece = board.piece_at(sq)
                    if piece:
                        squares.append(piece.symbol())
                    else:
                        squares.append('')
            msg.board_squares = squares

            self.board_state_pub.publish(msg)

        except Exception as e:
            self.get_logger().warn(f'Failed to publish board state: {e}')


def main(args=None):
    rclpy.init(args=args)
    node = StockfishNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
