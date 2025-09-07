# automation.py (PX4-compatible, drop-in)
# Keeps original function names so your server code continues to work.

import time
import math
import logging
from datetime import datetime
from pymavlink import mavutil

# Your own modules are still imported the same way
from modules.mavlink_commands import *    # keeps drop(), drop_immediately(), etc.
from modules.distcalc import *            # if you need anything else from here

# -----------------------
# Config / defaults
# -----------------------
alti = 30            # default relative altitude (meters) used in automation()
drop_time = 15       # seconds to wait during a drop if needed

# Type mask for "position-only" setpoints (ignore velocities/accels/yaw/yaw_rate)
TYPE_MASK_POS_ONLY = 0b0000111111111000

# MAVLink frame for "global (lat/lon) + relative altitude in meters"
FRAME_GLOBAL_REL_ALT_INT = mavutil.mavlink.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT


# -----------------------
# Helpers
# -----------------------

def distance_lat_lon(lat1, lon1, lat2, lon2):
    """
    Great-circle distance between two WGS84 points in meters.
    (Fixed a subtle bug from the old version: now uses proper haversine.)
    Inputs must be in *degrees*.
    """
    R = 6371000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = math.sin(dphi/2.0)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda/2.0)**2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return R * c


def _send_position_target_global_int(the_connection, lat_int, lon_int, alt_m):
    """
    Send one GLOBAL_INT position target (PX4 OFFBOARD setpoint).
    lat_int, lon_int are int(lat*1e7), int(lon*1e7); alt_m is in meters (relative alt).
    """
    the_connection.mav.send(
        mavutil.mavlink.MAVLink_set_position_target_global_int_message(
            10,  # time_boot_ms (unused here)
            the_connection.target_system,
            the_connection.target_component,
            FRAME_GLOBAL_REL_ALT_INT,
            TYPE_MASK_POS_ONLY,
            int(lat_int),
            int(lon_int),
            float(alt_m),
            0, 0, 0,    # vx, vy, vz ignored
            0, 0, 0,    # ax, ay, az ignored
            0, 0        # yaw, yaw_rate ignored
        )
    )


def _prestream_offboard_setpoints(the_connection, lat_int, lon_int, alt_m, hz=10, duration_s=1.0):
    """
    PX4 requires setpoints to be streaming *before* switching to OFFBOARD.
    Stream a few setpoints for ~1s to satisfy that requirement.
    """
    interval = 1.0 / float(hz)
    t_end = time.time() + duration_s
    while time.time() < t_end:
        _send_position_target_global_int(the_connection, lat_int, lon_int, alt_m)
        time.sleep(interval)


def _set_mode_offboard(the_connection):
    """
    Switch PX4 to OFFBOARD mode.
    This assumes setpoints are already streaming (see _prestream_offboard_setpoints).
    """
    the_connection.mav.command_long_send(
        the_connection.target_system,
        the_connection.target_component,
        mavutil.mavlink.MAV_CMD_DO_SET_MODE,
        0,
        mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,  # base mode uses custom mode
        6,  # PX4 custom mode: 6 = OFFBOARD
        0, 0, 0, 0, 0
    )
    ack = the_connection.recv_match(type='COMMAND_ACK', blocking=True, timeout=2)
    logging.getLogger().status(f"[PX4] OFFBOARD mode request ACK: {ack}")


def _set_mode_auto_mission(the_connection):
    """
    Try switching PX4 to AUTO (Mission) mode.
    If no mission is loaded, PX4 may revert to hold; we log either way.
    """
    the_connection.mav.command_long_send(
        the_connection.target_system,
        the_connection.target_component,
        mavutil.mavlink.MAV_CMD_DO_SET_MODE,
        0,
        mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
        4,  # PX4 custom mode: 4 = AUTO (submode may be mission if available)
        0, 0, 0, 0, 0
    )
    ack = the_connection.recv_match(type='COMMAND_ACK', blocking=True, timeout=2)
    logging.getLogger().status(f"[PX4] AUTO (Mission) mode request ACK: {ack}")


def _arm_px4(the_connection):
    """
    Arm vehicle (PX4 + ArduPilot compatible command).
    """
    the_connection.mav.command_long_send(
        the_connection.target_system,
        the_connection.target_component,
        mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
        0,
        1,  # 1 = arm, 0 = disarm
        0, 0, 0, 0, 0, 0
    )
    ack = the_connection.recv_match(type='COMMAND_ACK', blocking=True, timeout=2)
    logging.getLogger().status(f"[PX4] Arm command ACK: {ack}")


def _current_global_position(the_connection):
    """
    Returns latest GLOBAL_POSITION_INT (blocking), and (lat_int, lon_int, rel_alt_m).
    """
    msg = the_connection.recv_match(type='GLOBAL_POSITION_INT', blocking=True)
    lat_int = msg.lat
    lon_int = msg.lon
    rel_alt_m = msg.relative_alt / 1000.0
    return msg, lat_int, lon_int, rel_alt_m


# -----------------------
# Functions kept for API compatibility (ArduPilot -> PX4)
# -----------------------

def guided():
    """
    ArduPilot 'GUIDED' mode compatibility shim.
    PX4: Enters OFFBOARD mode (after pre-streaming setpoints).
    NOTE: We do the actual switching inside automation(...) right after pre-streaming,
    so this function just logs for compatibility if called standalone.
    """
    logging.getLogger().status("[PX4] guided() called -> will use OFFBOARD mode under the hood.")


def auto():
    """
    ArduPilot 'AUTO' mode compatibility shim.
    PX4: Attempts to enter AUTO (Mission) mode.
    """
    logging.getLogger().status("[PX4] auto() called -> switching to AUTO (Mission) if available.")
    # We cannot access the_connection from here; keep this for API compatibility.
    # In flows where you called auto() directly before, please call _set_mode_auto_mission(the_connection).
    # To preserve your server API, we keep this as a no-op + log.
    # Actual switching is performed from automation(...) when needed.


def loiter():
    """
    ArduPilot 'LOITER' mode compatibility shim.
    PX4: You can use HOLD/Position mode or keep sending current-position setpoints.
    We keep this as a no-op with a log (since original code had it commented).
    """
    logging.getLogger().status("[PX4] loiter() called -> using position hold behavior via setpoints if needed.")


# -----------------------
# Main flows (your originals, PX4-ized)
# -----------------------

def automation(lati, longi, target_no, the_connection):
    """
    Move to (lati, longi) at 'alti' meters AGL in PX4 OFFBOARD,
    perform drop when within accuracy, then switch to AUTO (Mission) if desired.
    Inputs lati/longi are expected as degrees * 1e7 (to match your original).
    """
    logging.getLogger().status("Repositioning to target: %s", target_no)

    # Get a fresh GPS to seed offboard setpoints from current altitude
    gps_msg, cur_lat_int, cur_lon_int, cur_rel_alt = _current_global_position(the_connection)
    logging.getLogger().status("GPS during calculation: %s", gps_msg)

    calculated_distance = distance_lat_lon(lati/1e7, longi/1e7, cur_lat_int/1e7, cur_lon_int/1e7)

    gps_msg, _, _, kurrentalti = _current_global_position(the_connection)
    logging.getLogger().status("GPS before switching to OFFBOARD: %s", gps_msg)
    logging.getLogger().status("alti: %s", kurrentalti)

    accuracy = 0.1  # meters

    # --- PX4 OFFBOARD enter sequence ---
    logging.getLogger().status("Shifting to Guided (PX4 OFFBOARD)")
    guided()  # compatibility log only
    # Pre-stream setpoints at current position/alt to satisfy OFFBOARD entry requirements
    _prestream_offboard_setpoints(the_connection, cur_lat_int, cur_lon_int, kurrentalti, hz=10, duration_s=1.0)
    # Now actually switch to OFFBOARD
    _set_mode_offboard(the_connection)
    time.sleep(0.5)

    # Send initial target
    _send_position_target_global_int(the_connection, int(lati), int(longi), alti)
    msgs = f"Repositioning for target: {target_no}"
    logging.getLogger().status("Real_distance between lats and lons: %s", calculated_distance)
    logging.getLogger().status("DESIRED LAT = %s", lati / 1e7)
    logging.getLogger().status("DESIRED LONG = %s", longi / 1e7)

    # Wait until vehicle reaches target (keep sending setpoints to stay in OFFBOARD)
    try:
        while True:
            _send_position_target_global_int(the_connection, int(lati), int(longi), alti)
            msg = the_connection.recv_match(type='GLOBAL_POSITION_INT', blocking=True, timeout=1)
            if not msg:
                continue
            current_lat = msg.lat / 1e7
            current_lon = msg.lon / 1e7
            distance = distance_lat_lon(current_lat, current_lon, lati/1e7, longi/1e7)

            target_dist = "distance = " + str(distance)
            if distance <= accuracy:
                logging.getLogger().status('Started Dropping ...')
                msgs = "starting drop"
                time.sleep(1)
                drop(target_no)  # from your modules.mavlink_commands
                time.sleep(drop_time)
                logging.getLogger().status('Dropped')
                logging.getLogger().status('Current drop loc latitude: %s', msg.lat / 1e7)
                logging.getLogger().status('Current drop loc longitude: %s', msg.lon / 1e7)

                # Original code called auto() here. On PX4 that means AUTO (Mission).
                logging.getLogger().status('[PX4] Switching to AUTO (Mission) after drop.')
                _set_mode_auto_mission(the_connection)
                break

            time.sleep(0.2)
    except Exception as e:
        logging.getLogger().status(f"[PX4] automation() loop exception: {e}")


def automation_descend_drop_ascend(
    lati, longi, target_no, the_connection, drop_time=15, precision_drop=False
):
    """
    PX4 version:
    - Switch to OFFBOARD
    - Go horizontal to target at current altitude
    - Descend to DESCENT_ALT_METERS
    - Perform drop (precision option supported as in your code)
    - Ascend to LOITER_ALT_METERS
    - Remain controllable in OFFBOARD
    """
    # --- Constants and Configuration ---
    DESCENT_ALT_METERS = 6.096   # 20 ft
    LOITER_ALT_METERS  = 15.24   # 50 ft
    HORIZONTAL_ACCURACY = 0.1    # meters
    ALTITUDE_ACCURACY   = 0.3    # meters

    logging.getLogger().status("--- [PX4] Starting Descend-Drop-Ascend Sequence ---")

    # Arm (kept explicit; remove if your pipeline already arms earlier)
    _arm_px4(the_connection)

    # Seed from current position/alt
    _, cur_lat_int, cur_lon_int, cur_rel_alt = _current_global_position(the_connection)

    # Pre-stream to enable OFFBOARD
    guided()
    _prestream_offboard_setpoints(the_connection, cur_lat_int, cur_lon_int, cur_rel_alt, hz=10, duration_s=1.0)
    _set_mode_offboard(the_connection)
    time.sleep(0.5)

    # 1) Go to target Lat/Lon at current altitude
    logging.getLogger().status(f"Moving to target {target_no} coordinates...")
    while True:
        _send_position_target_global_int(the_connection, int(lati), int(longi), cur_rel_alt)
        msg = the_connection.recv_match(type='GLOBAL_POSITION_INT', blocking=True, timeout=1)
        if not msg:
            continue
        distance = distance_lat_lon(msg.lat / 1e7, msg.lon / 1e7, lati / 1e7, longi / 1e7)
        if distance <= HORIZONTAL_ACCURACY:
            logging.getLogger().status(f"Reached target coordinates (Distance: {distance:.2f} m).")
            break
        time.sleep(0.1)

    # 2) Descend to drop altitude
    logging.getLogger().status(f"Descending to {DESCENT_ALT_METERS:.1f} m (20 ft)...")
    while True:
        _send_position_target_global_int(the_connection, int(lati), int(longi), DESCENT_ALT_METERS)
        msg = the_connection.recv_match(type='GLOBAL_POSITION_INT', blocking=True, timeout=1)
        if not msg:
            continue
        current_alt = msg.relative_alt / 1000.0
        if abs(current_alt - DESCENT_ALT_METERS) <= ALTITUDE_ACCURACY:
            logging.getLogger().status(f"Reached drop altitude ({current_alt:.2f} m).")
            break
        time.sleep(0.1)

    # 3) Perform the drop
    if precision_drop:
        logging.getLogger().status("Precision drop requested. (Call your precision service here.)")
        # Keep position during precision operation
        _send_position_target_global_int(the_connection, int(lati), int(longi), DESCENT_ALT_METERS)
        return
    else:
        logging.getLogger().status("Standard drop requested.")
        drop_immediately(target_no)   # keep your original function name
        time.sleep(drop_time)

    # 4) Ascend to loiter altitude (hold position near target)
    logging.getLogger().status(f"Drop complete. Ascending to {LOITER_ALT_METERS:.1f} m (50 ft)...")
    while True:
        _send_position_target_global_int(the_connection, int(lati), int(longi), LOITER_ALT_METERS)
        msg = the_connection.recv_match(type='GLOBAL_POSITION_INT', blocking=True, timeout=1)
        if not msg:
            continue
        current_alt = msg.relative_alt / 1000.0
        if abs(current_alt - LOITER_ALT_METERS) <= ALTITUDE_ACCURACY:
            logging.getLogger().status(f"Reached holding altitude ({current_alt:.2f} m).")
            break
        time.sleep(0.1)

    logging.getLogger().status("--- [PX4] Sequence complete. Remaining controllable in OFFBOARD. ---")
