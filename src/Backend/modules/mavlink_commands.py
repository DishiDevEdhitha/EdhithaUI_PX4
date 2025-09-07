from pymavlink import mavutil
import time
import logging

global the_connection

the_connection = None


def drop(id):
    """
    PX4 does not use MAV_CMD_DO_SET_SERVO by default.
    Instead, it expects MAV_CMD_DO_SET_ACTUATOR or MAV_CMD_DO_MOUNT_CONTROL,
    depending on how your payload release is mapped.

    ⚠️ Adapt this based on your PX4 mixer setup.
    For now, using MAV_CMD_DO_SET_ACTUATOR on actuator index.
    """
    logger = logging.getLogger()

    # Example: Assume actuator 0/1 mapped to drop servos
    if id == 1:
        actuator_index = 0
        value = 1.0   # fully actuated
    elif id == 2:
        actuator_index = 1
        value = 1.0
    elif id == 3:
        actuator_index = 0
        value = -1.0  # reset position
    elif id == 4:
        actuator_index = 1
        value = -1.0
    else:
        logger.error(f"Invalid ID: {id}. ID must be 1 to 4.")
        return

    logger.info(f"Triggering PX4 payload drop for ID {id}...")

    the_connection.mav.command_long_send(
        the_connection.target_system,
        the_connection.target_component,
        mavutil.mavlink.MAV_CMD_DO_SET_ACTUATOR,  # ✅ PX4 actuator command
        0,
        actuator_index,  # param1 = actuator index
        value,           # param2 = actuator value (-1..1)
        0, 0, 0, 0, 0
    )

    ack = the_connection.recv_match(type='COMMAND_ACK', blocking=True, timeout=5)
    if ack and ack.result == mavutil.mavlink.MAV_RESULT_ACCEPTED:
        logger.info(f"PX4 Drop acknowledged for ID {id}: OK")
    else:
        logger.error(f"PX4 Drop failed: {ack}")


def drop_immediately(id):
    """
    Immediate payload drop (PX4 version).
    Same as drop(), but does not wait for altitude.
    """
    logger = logging.getLogger()
    logger.info(f"Executing PX4 immediate drop for ID {id}...")
    drop(id)


def lock(channel, pwm_value=1500):
    """
    PX4: Locking payload usually means setting actuator back to neutral.
    Mapping depends on mixer setup.
    """
    logging.getLogger().status(f"Locking actuator {channel} with value {pwm_value}")
    drop_immediately(channel)


def toggle_connection():
    """
    Reconnects to PX4 SITL.
    """
    global the_connection
    try:
        the_connection = mavutil.mavlink_connection("udp:127.0.0.1:14550")  # ✅ PX4 default SITL port
        the_connection.wait_heartbeat()
        logging.getLogger().status(
            f"PX4 Heartbeat received (system {the_connection.target_system}, component {the_connection.target_component})"
        )
        return the_connection, True
    except Exception as e:
        logging.error(f"Failed to connect to PX4: {str(e)}")
        return None, False


def arm():
    try:
        the_connection.mav.command_long_send(
            the_connection.target_system,
            the_connection.target_component,
            mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
            0, 1, 0, 0, 0, 0, 0, 0
        )
        msg = the_connection.recv_match(type="COMMAND_ACK", blocking=True)
        return f"PX4 Armed: {msg}"
    except Exception as e:
        return f"Error in PX4 arm: {e}"


def disarm():
    try:
        the_connection.mav.command_long_send(
            the_connection.target_system,
            the_connection.target_component,
            mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
            0, 0, 0, 0, 0, 0, 0, 0
        )
        msg = the_connection.recv_match(type="COMMAND_ACK", blocking=True)
        return f"PX4 Disarmed: {msg}"
    except Exception as e:
        return f"Error in PX4 disarm: {e}"


def takeoffcommand():
    try:
        the_connection.mav.command_long_send(
            the_connection.target_system,
            the_connection.target_component,
            mavutil.mavlink.MAV_CMD_NAV_TAKEOFF,
            0, 0, 0, 0, 0, 0, 0, 10  # 10m takeoff
        )
        msg = the_connection.recv_match(type="COMMAND_ACK", blocking=True)
        return f"PX4 Takeoff: {msg}"
    except Exception as e:
        return f"Error in PX4 takeoff: {e}"


def rtlcommand():
    try:
        the_connection.mav.command_long_send(
            the_connection.target_system,
            the_connection.target_component,
            mavutil.mavlink.MAV_CMD_NAV_RETURN_TO_LAUNCH,
            0, 0, 0, 0, 0, 0, 0, 0
        )
        msg = the_connection.recv_match(type="COMMAND_ACK", blocking=True)
        return f"PX4 RTL: {msg}"
    except Exception as e:
        return f"Error in PX4 RTL: {e}"


def auto():
    """
    PX4: Auto mode = Mission mode.
    """
    try:
        the_connection.mav.command_long_send(
            the_connection.target_system,
            the_connection.target_component,
            mavutil.mavlink.MAV_CMD_DO_SET_MODE,
            0,
            mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
            4,  # PX4 Mission mode
            0, 0, 0, 0, 0
        )
        msg = the_connection.recv_match(type="COMMAND_ACK", blocking=True)
        return f"PX4 Auto: {msg}"
    except Exception as e:
        return f"Error in PX4 auto: {e}"


def loiter():
    """
    PX4: Hold mode.
    """
    try:
        the_connection.mav.command_long_send(
            the_connection.target_system,
            the_connection.target_component,
            mavutil.mavlink.MAV_CMD_DO_SET_MODE,
            0,
            mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
            3,  # PX4 Hold mode
            0, 0, 0, 0, 0
        )
        msg = the_connection.recv_match(type="COMMAND_ACK", blocking=True)
        return f"PX4 Loiter (Hold): {msg}"
    except Exception as e:
        return f"Error in PX4 loiter: {e}"


def guided():
    """
    PX4: Offboard mode.
    """
    try:
        the_connection.mav.command_long_send(
            the_connection.target_system,
            the_connection.target_component,
            mavutil.mavlink.MAV_CMD_DO_SET_MODE,
            0,
            mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
            6,  # PX4 Offboard mode
            0, 0, 0, 0, 0
        )
        msg = the_connection.recv_match(type="COMMAND_ACK", blocking=True)
        return f"PX4 Guided (Offboard): {msg}"
    except Exception as e:
        return f"Error in PX4 guided: {e}"


def stabilize():
    """
    PX4: Manual/Stabilized mode.
    """
    try:
        the_connection.mav.command_long_send(
            the_connection.target_system,
            the_connection.target_component,
            mavutil.mavlink.MAV_CMD_DO_SET_MODE,
            0,
            mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
            0,  # PX4 Manual/Stabilized
            0, 0, 0, 0, 0
        )
        msg = the_connection.recv_match(type="COMMAND_ACK", blocking=True)
        return f"PX4 Stabilize: {msg}"
    except Exception as e:
        return f"Error in PX4 stabilize: {e}"
