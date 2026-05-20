"""
Chess Vision Node using YOLOv8 for ROS2 Jazzy

Replaces the Darknet-based YOLO detection from the original ROS1 project.
Uses Ultralytics YOLOv8 to detect chess pieces from the camera feed,
splits the board into 64 squares, and classifies each square.

Camera input: subscribes to /camera/image_raw (sensor_msgs/Image)
Output: publishes BoardDetection on /chess/board_detection
"""

import rclpy
from rclpy.node import Node
from rcl_interfaces.msg import ParameterDescriptor

from sensor_msgs.msg import Image
from cv_bridge import CvBridge

from chess_msgs.msg import BoardDetection, SquareDetection

import cv2
import numpy as np

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False


# Square names in order a1..h1, a2..h2, ... a8..h8
SQUARE_NAMES = []
for rank in range(1, 9):
    for file_idx, file_char in enumerate('abcdefgh'):
        SQUARE_NAMES.append(f'{file_char}{rank}')


class ChessVisionNode(Node):
    """Detects chess pieces using YOLOv8 and publishes board state."""

    # Class labels for the trained YOLOv8 model
    # Adjust these to match your trained model's classes
    PIECE_CLASSES = {
        0: 'empty',
        1: 'white_pawn', 2: 'white_rook', 3: 'white_knight',
        4: 'white_bishop', 5: 'white_queen', 6: 'white_king',
        7: 'black_pawn', 8: 'black_rook', 9: 'black_knight',
        10: 'black_bishop', 11: 'black_queen', 12: 'black_king',
    }

    # Simplified 3-class model (like mogi_chess_ros_framework)
    SIMPLE_CLASSES = {
        0: 'empty',
        1: 'white',
        2: 'black',
    }

    def __init__(self):
        super().__init__('chess_vision_node')

        # --- Parameters ---
        self.declare_parameter(
            'model_path', '',
            ParameterDescriptor(description='Path to YOLOv8 .pt model file'))
        self.declare_parameter(
            'use_simple_model', True,
            ParameterDescriptor(
                description='Use simple 3-class model (empty/white/black)'))
        self.declare_parameter(
            'camera_topic', '/camera/image_raw',
            ParameterDescriptor(description='Camera image topic'))
        self.declare_parameter(
            'confidence_threshold', 0.5,
            ParameterDescriptor(description='YOLO detection confidence threshold'))
        self.declare_parameter(
            'board_corners', [0, 0, 640, 0, 640, 480, 0, 480],
            ParameterDescriptor(
                description='Board corner pixels [x1,y1,x2,y2,x3,y3,x4,y4] '
                            'TL,TR,BR,BL'))
        self.declare_parameter(
            'publish_annotated', True,
            ParameterDescriptor(description='Publish annotated debug image'))
        self.declare_parameter(
            'detection_rate', 2.0,
            ParameterDescriptor(description='Max detections per second'))

        self.model_path = self.get_parameter('model_path').value
        self.use_simple = self.get_parameter('use_simple_model').value
        self.cam_topic = self.get_parameter('camera_topic').value
        self.conf_thresh = self.get_parameter('confidence_threshold').value
        corners = self.get_parameter('board_corners').value
        self.board_corners = np.array(corners, dtype=np.float32).reshape(4, 2)
        self.publish_annotated = self.get_parameter('publish_annotated').value
        self.detection_rate = self.get_parameter('detection_rate').value

        self.bridge = CvBridge()
        self.model = None
        self.last_detection_time = self.get_clock().now()

        # Load YOLO model
        if YOLO_AVAILABLE and self.model_path:
            try:
                self.model = YOLO(self.model_path)
                self.get_logger().info(f'YOLOv8 model loaded: {self.model_path}')
            except Exception as e:
                self.get_logger().error(f'Failed to load YOLO model: {e}')
        elif not YOLO_AVAILABLE:
            self.get_logger().warn(
                'ultralytics not installed. '
                'Install with: pip install ultralytics')
        else:
            self.get_logger().warn(
                'No model_path specified. Vision will use color-based '
                'fallback detection.')

        # --- ROS2 interfaces ---
        self.detection_pub = self.create_publisher(
            BoardDetection, 'chess/board_detection', 10)

        if self.publish_annotated:
            self.annotated_pub = self.create_publisher(
                Image, 'chess/annotated_image', 10)

        self.image_sub = self.create_subscription(
            Image, self.cam_topic, self.image_callback, 10)

        self.get_logger().info(
            f'Chess vision node ready. Subscribed to: {self.cam_topic}')

    def image_callback(self, msg: Image):
        """Process incoming camera images."""
        # Rate limiting
        now = self.get_clock().now()
        dt = (now - self.last_detection_time).nanoseconds / 1e9
        if dt < 1.0 / self.detection_rate:
            return
        self.last_detection_time = now

        try:
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        except Exception as e:
            self.get_logger().error(f'CV Bridge error: {e}')
            return

        # Extract and warp the chessboard region
        squares = self._split_board_into_squares(cv_image)
        if squares is None:
            return

        # Classify each square
        detections = self._classify_squares(squares)

        # Build and publish detection message
        det_msg = BoardDetection()
        det_msg.header = msg.header
        det_msg.detections = detections
        det_msg.detected_fen = self._detections_to_fen(detections)
        self.detection_pub.publish(det_msg)

        # Publish annotated image
        if self.publish_annotated:
            annotated = self._draw_annotations(cv_image, detections)
            try:
                ann_msg = self.bridge.cv2_to_imgmsg(annotated, encoding='bgr8')
                ann_msg.header = msg.header
                self.annotated_pub.publish(ann_msg)
            except Exception as e:
                self.get_logger().warn(f'Failed to publish annotated image: {e}')

    def _split_board_into_squares(self, image):
        """
        Warp the chessboard to a top-down view and split into 64 squares.
        Returns dict mapping square_name -> cropped image.
        """
        # Destination: 400x400 top-down view
        dst_size = 400
        dst_corners = np.array([
            [0, 0], [dst_size, 0],
            [dst_size, dst_size], [0, dst_size]
        ], dtype=np.float32)

        try:
            M = cv2.getPerspectiveTransform(self.board_corners, dst_corners)
            warped = cv2.warpPerspective(image, M, (dst_size, dst_size))
        except Exception as e:
            self.get_logger().warn(f'Perspective transform failed: {e}')
            return None

        sq_size = dst_size // 8
        squares = {}

        for rank in range(8):      # 0=rank8 (top) to 7=rank1 (bottom)
            for file in range(8):   # 0=a (left) to 7=h (right)
                x1 = file * sq_size
                y1 = rank * sq_size
                x2 = x1 + sq_size
                y2 = y1 + sq_size
                square_img = warped[y1:y2, x1:x2]

                # Square naming: file a-h, rank 8 down to 1
                actual_rank = 8 - rank
                file_char = chr(ord('a') + file)
                sq_name = f'{file_char}{actual_rank}'
                squares[sq_name] = square_img

        return squares

    def _classify_squares(self, squares: dict):
        """
        Classify each square using YOLO or fallback color analysis.
        Returns list of SquareDetection messages.
        """
        detections = []

        if self.model is not None:
            # Batch all square images for YOLO inference
            sq_names = list(squares.keys())
            sq_images = [squares[name] for name in sq_names]

            try:
                results = self.model.predict(
                    sq_images,
                    conf=self.conf_thresh,
                    verbose=False
                )

                for name, result in zip(sq_names, results):
                    det = SquareDetection()
                    det.square = name

                    if len(result.boxes) > 0:
                        # Take highest confidence detection
                        best_idx = result.boxes.conf.argmax()
                        cls_id = int(result.boxes.cls[best_idx])
                        conf = float(result.boxes.conf[best_idx])

                        classes = (self.SIMPLE_CLASSES if self.use_simple
                                   else self.PIECE_CLASSES)
                        det.piece_type = classes.get(cls_id, 'unknown')
                        det.confidence = conf

                        box = result.boxes.xyxy[best_idx]
                        det.x_center = float((box[0] + box[2]) / 2)
                        det.y_center = float((box[1] + box[3]) / 2)
                    else:
                        det.piece_type = 'empty'
                        det.confidence = 1.0 - self.conf_thresh

                    detections.append(det)

            except Exception as e:
                self.get_logger().warn(f'YOLO inference error: {e}')
                detections = self._fallback_classify(squares)
        else:
            detections = self._fallback_classify(squares)

        return detections

    def _fallback_classify(self, squares: dict):
        """
        Fallback: classify squares by color histogram analysis.
        Distinguishes empty, white piece, black piece based on
        pixel intensity in the center region.
        """
        detections = []

        for name, img in squares.items():
            det = SquareDetection()
            det.square = name

            # Analyze center region (avoid square borders)
            h, w = img.shape[:2]
            margin = int(0.2 * min(h, w))
            center = img[margin:h - margin, margin:w - margin]

            if center.size == 0:
                det.piece_type = 'empty'
                det.confidence = 0.3
                detections.append(det)
                continue

            # Convert to grayscale and analyze
            gray = cv2.cvtColor(center, cv2.COLOR_BGR2GRAY)
            mean_val = np.mean(gray)
            std_val = np.std(gray)

            # Determine square color (light or dark) based on position
            file_idx = ord(name[0]) - ord('a')
            rank_idx = int(name[1]) - 1
            is_light_square = (file_idx + rank_idx) % 2 == 1

            # Heuristic: pieces create higher std deviation
            # and different mean than empty squares
            if std_val < 15:
                det.piece_type = 'empty'
                det.confidence = 0.6
            elif mean_val > 160:
                det.piece_type = 'white'
                det.confidence = 0.5
            elif mean_val < 80:
                det.piece_type = 'black'
                det.confidence = 0.5
            else:
                # Ambiguous - use square color context
                if is_light_square:
                    det.piece_type = 'black' if mean_val < 120 else 'empty'
                else:
                    det.piece_type = 'white' if mean_val > 100 else 'empty'
                det.confidence = 0.4

            detections.append(det)

        return detections

    def _detections_to_fen(self, detections: list) -> str:
        """
        Convert square detections to a FEN-like string.
        For simple model (empty/white/black), uses generic pieces.
        """
        # Build 8x8 board array
        board = [['' for _ in range(8)] for _ in range(8)]

        for det in detections:
            file_idx = ord(det.square[0]) - ord('a')
            rank_idx = int(det.square[1]) - 1

            if det.piece_type == 'empty':
                board[rank_idx][file_idx] = ''
            elif det.piece_type == 'white' or det.piece_type.startswith('white_'):
                # Map to piece symbols
                piece_map = {
                    'white': 'P', 'white_pawn': 'P', 'white_rook': 'R',
                    'white_knight': 'N', 'white_bishop': 'B',
                    'white_queen': 'Q', 'white_king': 'K',
                }
                board[rank_idx][file_idx] = piece_map.get(
                    det.piece_type, 'P')
            elif det.piece_type == 'black' or det.piece_type.startswith('black_'):
                piece_map = {
                    'black': 'p', 'black_pawn': 'p', 'black_rook': 'r',
                    'black_knight': 'n', 'black_bishop': 'b',
                    'black_queen': 'q', 'black_king': 'k',
                }
                board[rank_idx][file_idx] = piece_map.get(
                    det.piece_type, 'p')

        # Convert to FEN (rank 8 first)
        fen_rows = []
        for rank in range(7, -1, -1):
            row_str = ''
            empty_count = 0
            for file in range(8):
                piece = board[rank][file]
                if piece:
                    if empty_count > 0:
                        row_str += str(empty_count)
                        empty_count = 0
                    row_str += piece
                else:
                    empty_count += 1
            if empty_count > 0:
                row_str += str(empty_count)
            fen_rows.append(row_str)

        return '/'.join(fen_rows)

    def _draw_annotations(self, image, detections):
        """Draw detection results on the image for debugging."""
        annotated = image.copy()

        for det in detections:
            file_idx = ord(det.square[0]) - ord('a')
            rank_idx = int(det.square[1]) - 1

            # Approximate pixel position (using board_corners transform)
            # This is simplified - in practice you'd use the inverse transform
            color = (0, 255, 0)  # green for empty
            if 'white' in det.piece_type:
                color = (255, 255, 255)
            elif 'black' in det.piece_type:
                color = (0, 0, 255)

            label = f'{det.square}:{det.piece_type[:3]}'
            # Place text roughly
            x = int(self.board_corners[0][0] +
                    file_idx * (self.board_corners[1][0] -
                                self.board_corners[0][0]) / 8)
            y = int(self.board_corners[0][1] +
                    (7 - rank_idx) * (self.board_corners[3][1] -
                                       self.board_corners[0][1]) / 8)
            cv2.putText(annotated, label, (x, y),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.3, color, 1)

        return annotated


def main(args=None):
    rclpy.init(args=args)
    node = ChessVisionNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
