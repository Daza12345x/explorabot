#!/usr/bin/env python3

import rclpy
from rclpy.node import Node

from geometry_msgs.msg import Twist


class CmdVelBridge(Node):

    def __init__(self):
        super().__init__('cmd_vel_bridge')
        self.subscription = self.create_subscription(
            Twist, '/cmd_vel', self.callback, 10)
        self.publisher = self.create_publisher(
            Twist, '/diff_cont/cmd_vel_unstamped', 10)
        self.get_logger().info(
            'Bridging /cmd_vel -> /diff_cont/cmd_vel_unstamped')

    def callback(self, msg):
        self.publisher.publish(msg)


def main():
    rclpy.init()
    node = CmdVelBridge()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
