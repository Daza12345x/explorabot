"""Lo que comparten el explorador y la patrulla: pose, metas de Nav2 y marcadores."""
import math

from action_msgs.msg import GoalStatus
from geometry_msgs.msg import Point
from nav2_msgs.action import NavigateToPose
from rclpy.action import ActionClient
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from std_msgs.msg import ColorRGBA
from std_srvs.srv import Trigger
from tf2_ros import Buffer, TransformException, TransformListener
from visualization_msgs.msg import Marker

# Quien se suscribe tarde recibe igual el ultimo mensaje
QOS_FIJO = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                      reliability=ReliabilityPolicy.RELIABLE)


def color(r, g, b, a=1.0):
    return ColorRGBA(r=float(r), g=float(g), b=float(b), a=float(a))


def marca(nodo, ns, ident, tipo, xyz, escala, rgba, marco='map', texto='', puntos=()):
    m = Marker()
    m.header.frame_id = marco
    if marco == 'map':
        m.header.stamp = nodo.get_clock().now().to_msg()
    else:
        m.frame_locked = True
    m.ns, m.id, m.type, m.action = ns, ident, tipo, Marker.ADD
    m.pose.position = Point(x=float(xyz[0]), y=float(xyz[1]), z=float(xyz[2]))
    m.pose.orientation.w = 1.0
    m.scale.x, m.scale.y, m.scale.z = map(float, escala)
    m.color, m.text = rgba, texto
    m.points = [Point(x=float(p[0]), y=float(p[1]), z=float(p[2])) for p in puntos]
    return m


class Navegador:
    """Pose del carrito y una meta de Nav2 a la vez, sin bloquear el nodo."""

    def __init__(self, nodo):
        self.nodo = nodo
        self.tf = Buffer()
        self._oyente = TransformListener(self.tf, nodo)
        self._cliente = ActionClient(nodo, NavigateToPose, 'navigate_to_pose')
        # El servidor de metas aparece antes de estar activo, y entonces las rechaza
        self._cliente_activo = nodo.create_client(Trigger, '/lifecycle_manager_navigation/is_active')
        self._activo, self._pregunta = False, None
        self._turno = 0           # descarta respuestas de metas ya reemplazadas
        self._manejador = None
        self.activa = False

    def pose(self):
        """(x, y, giro) en el mapa, o None si aun no se sabe."""
        try:
            t = self.tf.lookup_transform('map', 'base_footprint', Time()).transform
        except TransformException:
            return None
        q = t.rotation
        return (t.translation.x, t.translation.y,
                math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z)))

    def listo(self):
        """True cuando Nav2 esta activo. Se consulta varias veces: no bloquea."""
        if not self._activo:
            if self._pregunta is not None and self._pregunta.done():
                self._activo, self._pregunta = self._pregunta.result().success, None
            elif self._pregunta is None and self._cliente_activo.service_is_ready():
                self._pregunta = self._cliente_activo.call_async(Trigger.Request())
        return self._activo and self._cliente.server_is_ready()

    def ir(self, x, y, giro, al_terminar):
        """Reemplaza la meta actual. al_terminar(bool) solo se llama si nadie la reemplazo."""
        self._turno += 1
        turno = self._turno
        self.activa = True
        meta = NavigateToPose.Goal()
        meta.pose.header.frame_id = 'map'
        meta.pose.header.stamp = self.nodo.get_clock().now().to_msg()
        meta.pose.pose.position.x, meta.pose.pose.position.y = float(x), float(y)
        meta.pose.pose.orientation.z = math.sin(giro / 2)
        meta.pose.pose.orientation.w = math.cos(giro / 2)

        def fin(ok):
            if turno == self._turno:
                self.activa, self._manejador = False, None
                al_terminar(ok)

        def aceptada(futuro):
            manejador = futuro.result()
            if not manejador.accepted:
                fin(False)
                return
            if turno == self._turno:
                self._manejador = manejador
            else:
                manejador.cancel_goal_async()     # la cancelaron antes de aceptarla
                return
            manejador.get_result_async().add_done_callback(
                lambda f: fin(f.result().status == GoalStatus.STATUS_SUCCEEDED))

        self._cliente.send_goal_async(meta).add_done_callback(aceptada)

    def cancelar(self):
        self._turno += 1
        if self._manejador is not None:
            self._manejador.cancel_goal_async()
        self.activa, self._manejador = False, None
