from PIL import Image
import math
import pickle
import time
import requests
from io import *
import pandas
import os
from modules.logger_config import *
from geopy.distance import distance
from geopy import Point
from typing import Tuple

GSD = 4.34
orange_text = '\033[93m'  # ANSI escape code for orange text
reset_color = '\033[0m'
latitudes = ["null", "null", "null", "null", "null"]
longitudes = ["null", "null", "null", "null", "null"]

def correct_gps_offset(lat: float, lon: float, yaw_deg: float, offset_m: float = -2.5) -> Tuple[float, float]:
    """
    Corrects a GPS coordinate for a consistent offset to the right of a given heading.

    Args:
        lat (float): Original latitude in decimal degrees.
        lon (float): Original longitude in decimal degrees.
        yaw_deg (float): The heading in degrees, with 0 as North and increasing clockwise.
        offset_m (float): The offset distance in meters to the right of the heading.

    Returns:
        tuple[float, float]: A tuple containing the corrected latitude and longitude.
    """
    # WGS84 Earth's semi-major axis radius in meters
    R = 6378137.0

    # Convert angles from degrees to radians for trigonometric functions
    lat_rad = math.radians(lat)
    yaw_rad = math.radians(yaw_deg)

    # Calculate the East-West (dx) and North-South (dy) components of the offset
    # The negative sign for dy_n is because a positive sine for a clockwise yaw
    # (e.g., 90 degrees East) corresponds to a southerly (negative North) offset.
    dx_east = offset_m * math.cos(yaw_rad)
    dy_north = -offset_m * math.sin(yaw_rad)

    # Calculate the change in latitude and longitude in degrees
    delta_lat = (dy_north / R) * (180.0 / math.pi)
    delta_lon = (dx_east / (R * math.cos(lat_rad))) * (180.0 / math.pi)

    # Apply the correction to the original coordinates
    corrected_lat = lat + delta_lat
    corrected_lon = lon + delta_lon

    return corrected_lat, corrected_lon

def calculate_offset_lat_long(lat_raw, lon_raw, heading, offset_m = 0):

    lat = lat_raw / 1e7
    lon = lon_raw / 1e7

    """
    Given a latitude, longitude, heading (degrees from north), and offset in meters,
    return the new latitude and longitude.
    """
    origin = Point(lat, lon)
    # Distance takes kilometers, so convert meters to km
    d = distance(meters=offset_m)
    destination = d.destination(point=origin, bearing=heading)
    return destination.latitude, destination.longitude

def read_dict_from_file(pickle_path):
    while True:
        try:
            # Synchronous code to read from the file
            with open(pickle_path, 'rb') as file:
                loaded_dict = pickle.load(file)
            return loaded_dict
        except Exception as e:
            print('Error occurred while loading the cam_wps:', e)
            time.sleep(0.2133253665)


def get_midpoint(image_path):
    # Open the image
    print("Getting midpoint from image",  flush=True)
    response = requests.get(image_path)

# Check if the request was successful
    if response.status_code == 200:
        # Open the image from the response content
        img = Image.open(BytesIO(response.content))
        # img.show()
        # Get the width and height of the image
        width, height = img.size
        # Calculate the mid_x and mid_y coordinates
        mid_x = width // 2
        # print("in midpoint fxn")
        mid_y = height // 2
        print("midpoints", mid_x, mid_y, flush=True)
        return (mid_x, mid_y)
    else:
        print("L bro", flush=True)


def newlatlon(lat, lon, hdg, dist, movementHead, heading):
    lati = math.radians(lat)
    longi = math.radians(lon)
    rade = 6367489
    AD = dist/rade
    sumofangles = (hdg + movementHead) % 360
    newheading = math.radians(sumofangles)
    newlati = math.asin(math.sin(lati)*math.cos(AD) +
                        math.cos(lati)*math.sin(AD)*math.cos(newheading))
    newlongi = longi + math.atan2(math.sin(newheading)*math.sin(AD)
                                  * math.cos(lati), math.cos(AD)-math.sin(lati)*math.sin(newlati))
    
    print(newlati, newlongi)
    

    ret_lat0 = int(round(math.degrees(newlati*1e7)))
    ret_lon0 = int(round(math.degrees(newlongi*1e7)))

    print(ret_lat0, ret_lon0, heading, flush=True)

     # --------------------------

    ret_lat, ret_lon = calculate_offset_lat_long(ret_lat0, ret_lon0, heading)
    #ret_lat, ret_lon = correct_gps_offset(ret_lat, ret_lon, heading, offset_m=-3.2)

    ret_lat = int(ret_lat * 1e7)  # 130344181
    ret_lon = int(ret_lon * 1e7)   # 775666914


     # --------------------------

    # print("Latitude and Longitude in newlatlon: %s and %s", ret_lat, ret_lon)
    return ret_lat, ret_lon


def lat_long_calculation(csv_path, img_path, image_name, x_cord, y_cord, target_no, ros=False):
    print("Calculating Latitude and Longitude", flush=True)
    print(img_path, flush=True)
    point2 = get_midpoint(img_path)
    point1 = (x_cord, y_cord)
    # print("midpoint in picture: %s",point2 )

    # calculate the distance between the two points in pixels

    pixel_distance = math.sqrt(
        (point2[0] - point1[0])**2 + (point2[1] - point1[1])**2)
    # calculate the angle between the two points in radians
    angle = math.degrees((math.atan2(point2[1] - point1[1], point2[0] - point1[0]))) - 90
    theta = math.degrees((math.atan2(point2[1] - point1[1], point2[0] - point1[0])))

    if theta < 0:
        theta = 360 + theta

    # convert the pixel distance to real-life distance using the GSD constant
    real_distance_gsd = (pixel_distance * GSD)/100
    logging.info("Real distance GSD: %s",real_distance_gsd )

    df = None
    while df == None:
        try:
            df = pandas.read_csv(csv_path)
            break
        except Exception as e:
            # logging.info('Error loading the csv file, reloading... %s', e)
            time.sleep(1)
            continue

    index = int(os.path.basename(image_name)[-9:-4])
    # logging.info('index: %s', index)
    while True:
        if index in df.index:
            break
        else:
            # logging.info("Waiting for data")
            time.sleep(0.1)
            # continue
    row = df.loc[index]
    if ros:
        lat_to_use, long_to_use, alt_to_use, heading_to_use, yaw, = row[
            'latitude'], row['longitude'], row['altitude'], row['orientation_w'], row['yaw']
        #lat_to_use,long_to_use = correct_gps_offset(lat_to_use, long_to_use, heading_to_use, offset_m=-2.5)
    else:
        lat_to_use, long_to_use, alt_to_use, heading_to_use, yaw, = row[
            'lat'], row['lon'], row['alt'], row['head'], row['yaw']
     
    # logging.info("Index of data %s", df.loc[index])
    print("Latitude: ", lat_to_use, "Longitutde: ", long_to_use, "Heading: ", heading_to_use, flush=True)
    if lat_to_use == None:
        # logging.info("NO LAT AND LON FOUND, EXITNG FUNCTION")
        return
    if yaw == None:
        yaw = 0

    logging.info('Desired Latitude and Longitude sent ....')
    logging.info("Pixel distance: %s", pixel_distance)
    logging.info("Angle: %s", angle)
    logging.info("Calculated Real-life distance: %s", real_distance_gsd)

    value = newlatlon(lat_to_use, long_to_use, yaw, real_distance_gsd, angle, heading_to_use)

    print("Found Real latitude and longitude: ", value, flush=True)
    lati = value[0]
    longi = value[1]
    
    
    latitudes[target_no-1] = lati
    longitudes[target_no-1] = longi

    logging.info("saved target lat and long: %s, %s", lati, longi)
    global msgs
    msgs = "Saved target "+str(target_no) + \
        " for lat and long:"+str(lati/1e7) + " ,"+str(longi/1e7)

    print(msgs, flush=True)
    # print(latitudes, longitudes, flush=True)

    return latitudes, longitudes
    # logging.info("Lats and Longs: %s", (latitudes, longitudes))
