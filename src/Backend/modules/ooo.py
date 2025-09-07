from pymavlink import mavutil

# Connect to PX4 SITL (default is udp:127.0.0.1:14550)
print("Connecting to PX4 SITL on udp:127.0.0.1:14550 ...")
the_connection = mavutil.mavlink_connection('udp:127.0.0.1:14550')

# Wait for the first heartbeat to confirm connection
the_connection.wait_heartbeat()
print("✅ Heartbeat received from system (system %u component %u)" %
      (the_connection.target_system, the_connection.target_component))

# Example: Try switching PX4 into Mission (AUTO) mode
# MAV_CMD_DO_SET_MODE = 176
# param1 = 1 → base_mode (enable custom mode)
# param2 = 4 → custom_mode (PX4: 4 = AUTO)
print("Sending command to switch PX4 into AUTO mode...")
the_connection.mav.command_long_send(
    the_connection.target_system,    # Target system ID
    the_connection.target_component, # Target component ID
    mavutil.mavlink.MAV_CMD_DO_SET_MODE, # 176
    0,                               # Confirmation
    1,                               # Base mode (custom mode enabled)
    4,                               # PX4 custom mode: AUTO
    0, 0, 0, 0, 0                    # Unused params
)

# Wait for acknowledgment
msg = the_connection.recv_match(type='COMMAND_ACK', blocking=True, timeout=5)
if msg:
    print(f"✅ Command ACK received: {msg}")
else:
    print("❌ No ACK received for mode change.")
