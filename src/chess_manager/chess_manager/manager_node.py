"""
Chess Game Manager for ROS2 Jazzy

Central orchestrator that manages the game state, coordinates between
the Stockfish AI, vision system, and robot arm. Replaces chess_manager
from the original ROS1 MOGI-ROS/ROS_Chess project.

Game loop:
  1. Publish current board state
  2. Wait for the current player's move
     - AI: from chess/ai_move topic
     - Human: from chess/human_move topic (via vision tracker)
  3. Validate the move
  4. Call ExecuteMove service to physically move the piece
  5. Update board state
  6. Repeat
"""

import rclpy
from rclpy.node import Node
from rclpy.callback_groups import ReentrantCallbackGroup
from rcl_interfaces.msg import ParameterDescriptor

from chess_msgs.msg import BoardState, ChessMove
from chess_msgs.srv import ExecuteMove
from std_msgs.msg import String

import chess


class ChessManagerNode(Node):
    """Orchestrates the full chess game."""

    def __init__(self):
        super().__init__('chess_manager')
        self.cb_group = ReentrantCallbackGroup()

        # Parameters
        self.declare_parameter(
            'sim', True,
            ParameterDescriptor(description='Running in simulation'))
        self.declare_parameter(
            'human_side', 'w',
            ParameterDescriptor(description='Human player side'))
        self.declare_parameter(
            'auto_execute', True,
            ParameterDescriptor(description='Auto-execute AI moves on arm'))
        self.declare_parameter(
            'initial_fen', chess.STARTING_FEN,
            ParameterDescriptor(description='Starting position FEN'))

        self.sim = self.get_parameter('sim').value
        self.human_side = self.get_parameter('human_side').value
        self.auto_execute = self.get_parameter('auto_execute').value
        initial_fen = self.get_parameter('initial_fen').value

        # Game state
        self.board = chess.Board(initial_fen)
        self.move_history = []
        self.game_active = True

        # --- ROS2 interfaces ---

        # Publishers
        self.board_pub = self.create_publisher(
            BoardState, 'chess/board_state', 10)
        self.status_pub = self.create_publisher(
            String, 'chess/game_status', 10)

        # Subscribers
        self.ai_move_sub = self.create_subscription(
            ChessMove, 'chess/ai_move',
            self.ai_move_callback, 10,
            callback_group=self.cb_group)
        self.human_move_sub = self.create_subscription(
            ChessMove, 'chess/human_move',
            self.human_move_callback, 10,
            callback_group=self.cb_group)

        # Service client for arm execution
        self.execute_client = self.create_client(
            ExecuteMove, 'chess/execute_move',
            callback_group=self.cb_group)

        # Timer to periodically publish board state
        self.state_timer = self.create_timer(
            1.0, self.publish_board_state)

        # Initial state publication
        self.publish_board_state()

        side_name = 'White' if self.human_side == 'w' else 'Black'
        self.get_logger().info(
            f'Chess manager started. Human plays {side_name}. '
            f'Sim: {self.sim}')

    def publish_board_state(self):
        """Publish the current board state."""
        if not self.game_active:
            return

        msg = BoardState()
        msg.fen = self.board.fen()
        msg.side_to_move = 'w' if self.board.turn == chess.WHITE else 'b'
        msg.is_check = self.board.is_check()
        msg.is_checkmate = self.board.is_checkmate()
        msg.is_stalemate = self.board.is_stalemate()
        msg.is_game_over = self.board.is_game_over()

        if self.board.is_game_over():
            msg.result = self.board.result()
            self.game_active = False
        else:
            msg.result = '*'

        if self.move_history:
            msg.last_move_uci = self.move_history[-1]
        else:
            msg.last_move_uci = ''

        # Fill board squares
        squares = []
        for rank in range(8):
            for file in range(8):
                sq = chess.square(file, rank)
                piece = self.board.piece_at(sq)
                squares.append(piece.symbol() if piece else '')
        msg.board_squares = squares

        self.board_pub.publish(msg)

        # Publish game status
        status = String()
        if msg.is_checkmate:
            winner = 'Black' if msg.side_to_move == 'w' else 'White'
            status.data = f'checkmate_{winner}_wins'
            self.get_logger().info(f'CHECKMATE! {winner} wins!')
        elif msg.is_stalemate:
            status.data = 'stalemate_draw'
            self.get_logger().info('STALEMATE! Draw!')
        elif msg.is_game_over:
            status.data = f'game_over_{msg.result}'
        elif msg.is_check:
            status.data = f'check_{msg.side_to_move}_to_move'
        else:
            status.data = f'{msg.side_to_move}_to_move'
        self.status_pub.publish(status)

    def ai_move_callback(self, msg: ChessMove):
        """Handle a move from the AI player."""
        if not self.game_active:
            return

        current_side = 'w' if self.board.turn == chess.WHITE else 'b'
        if current_side == self.human_side:
            self.get_logger().warn('Received AI move but it is human turn!')
            return

        self._process_move(msg, source='AI')

    def human_move_callback(self, msg: ChessMove):
        """Handle a move from the human player (detected by vision)."""
        if not self.game_active:
            return

        current_side = 'w' if self.board.turn == chess.WHITE else 'b'
        if current_side != self.human_side:
            self.get_logger().warn('Received human move but it is AI turn!')
            return

        self._process_move(msg, source='Human')

    def _process_move(self, move_msg: ChessMove, source: str):
        """Validate and execute a chess move."""
        uci_str = move_msg.from_square + move_msg.to_square
        if move_msg.promotion:
            uci_str += move_msg.promotion

        self.get_logger().info(f'{source} move: {uci_str}')

        try:
            move = chess.Move.from_uci(uci_str)
        except ValueError:
            self.get_logger().error(f'Invalid UCI move: {uci_str}')
            return

        if move not in self.board.legal_moves:
            self.get_logger().error(
                f'Illegal move: {uci_str}. '
                f'Legal moves: {[m.uci() for m in self.board.legal_moves]}')
            return

        # If AI move and auto_execute, send to arm
        if source == 'AI' and self.auto_execute:
            self._execute_on_arm(move_msg)

        # Apply the move on internal board
        san = self.board.san(move)
        self.board.push(move)
        self.move_history.append(uci_str)

        self.get_logger().info(
            f'Move {len(self.move_history)}: {san} ({uci_str}) by {source}')
        self.get_logger().info(f'Board:\n{self.board}')

        # Publish updated state
        self.publish_board_state()

    def _execute_on_arm(self, move_msg: ChessMove):
        """Send the move to the arm controller service."""
        if not self.execute_client.wait_for_service(timeout_sec=2.0):
            self.get_logger().warn(
                'Arm ExecuteMove service not available. '
                'Skipping physical execution.')
            return

        request = ExecuteMove.Request()
        request.move = move_msg

        future = self.execute_client.call_async(request)
        future.add_done_callback(self._arm_execution_done)

    def _arm_execution_done(self, future):
        """Handle arm execution result."""
        try:
            result = future.result()
            if result.success:
                self.get_logger().info(f'Arm: {result.message}')
            else:
                self.get_logger().warn(f'Arm execution failed: {result.message}')
        except Exception as e:
            self.get_logger().error(f'Arm service call failed: {e}')


def main(args=None):
    rclpy.init(args=args)
    node = ChessManagerNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
