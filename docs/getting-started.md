# Getting started: Sentinel Sea

Sentinel Sea shows the ships around you on a live map, heard by your own radio. This guide takes you from a fresh install to your first ships. Do each step in order, and check you see what it says before going on.

You need:

- Sentinel Sea installed and running. [How to install it](https://github.com/barrygee/sentinel-sea#install).
- An RTL-SDR dongle, plugged in, with an aerial that hears marine VHF (162 MHz). A place with a clear view of the water hears the most.
- An internet connection for step 3, to download maps. After that it works without one.

## 1. Open Sentinel Sea

Open **http://localhost:8130** in your browser. From a phone or another computer, use this computer's IP address instead, such as `http://192.168.1.20:8130`.

**You should see:** the Sentinel Sea page, with a card saying **No map tiles downloaded**.

## 2. Set your location

1. Open **Settings**: the gear at the bottom right.
2. Go to **App Settings** and open **NAME & LOCATION**.
3. Under **Location**, type your latitude and longitude. To find them, right-click your home in Google Maps: the first line of the menu is the latitude, then the longitude.
4. Click **APPLY CHANGES**.

**You should see:** your latitude and longitude still there after you reload the page. The map opens on this place.

## 3. Download a map

1. In **Settings**, go to **App Settings**, open **MAP** and find **Offline Maps**.
2. Press **DRAW AREA** and draw on the map, or press **WHOLE WORLD**. The whole world needs up to 2.6 GB; a smaller area is quicker.
3. Press **DOWNLOAD**.

**You should see:** the download finish. When you close Settings, the card now says **No SDR configured**.

## 4. Set up your dongle

SDR Manager looks after the dongles. One runs on each computer, shared by all its Sentinel apps. In **Settings**, go to **SDR** and open **DEVICES**.

**If This machine is listed**, Sentinel Sea runs SDR Manager:

1. Go to **App Settings**, open **ACCESS** and find **SDR Manager Password**. Type a password of 8 characters or more twice, then click **SAVE PASSWORD**.
2. Go back to **SDR**, open **DEVICES**, and click the pencil beside your dongle.
3. Type a **NAME**, such as `AIS`. Leave **OUTPUT PORT** as it is, and click **APPLY CHANGES**.
4. Click **ADD** beside the dongle.

**If This machine is not listed**, another Sentinel app on this computer runs SDR Manager. Set the dongle up in that app, as above, then add it here:

1. Click **+ ADD A NEW SENTINEL HOST**.
2. Type `127.0.0.1` as the **IP address**, a **Label**, and the **SDR Manager password** you set in the other app. Leave **Port** at 8000.
3. Click **ADD**. A certificate fingerprint appears.
4. In the other app, go to **App Settings**, open **ACCESS** and find **Secure Connection**. If the fingerprint there is the same, click **TRUST AND ADD**.
5. Click **ADD** beside the dongle.

**You should see:** your dongle listed by its name, with its switch on and no **ADD** beside it any more. If it isn't listed, unplug it, plug it in again, and run `sentinel-sea doctor`.

## 5. Choose the dongle for ships

1. In **Settings**, go to **SEA**, open **DATA SOURCES** and find **AIS SDR**.
2. Choose your dongle, then click **APPLY CHANGES**.
3. Close Settings.

**You should see:** the map, with ships on it as their signals are heard. Near the coast that takes a few minutes: a moored ship sends its position only every three minutes, and its name every six. Sentinel Sea keeps listening after you close the page.

If a yellow notice says the AIS SDR could not be reached, check that the dongle is plugged in and switched on in **Settings › SDR**. Sentinel Sea tries it again every minute.

## 6. Find a ship

1. Open the **FILTER** tab in the side panel. If you can't see the panel, the button at the bottom left opens it.
2. Type a name, MMSI, type or destination in the search box, or pick a ship from the list. The list holds the ships in the part of the map you can see.

**You should see:** the ship's details open, with its type, destination, speed and course, and its track drawn on the map. The buttons under **FILTER** show one kind of ship at a time.

## 7. Choose what the map shows

1. In **Settings**, go to **SEA**, open **MAP** and find **Map Layers**.
2. Switch **Vessel labels**, **Range rings**, **Ferry routes** and **Ports** on or off, then click **APPLY CHANGES**.

**You should see:** the map change as you press each switch. With **Ports** on, the **FILTER** list also has the ports: open one to see its VHF channels. To choose what a ship's label says, open **LABELS** in **Settings › SEA**.

## Everyday use

On Linux, starting, stopping and restarting need `sudo`; on a Mac, leave it out.

| To | Run |
| --- | --- |
| Start | `sudo sentinel-sea start` |
| Stop | `sudo sentinel-sea stop` (your settings are kept) |
| Update | `sentinel-sea update` |
| See what's wrong | `sentinel-sea status`, then `sentinel-sea doctor` |
| Read the log | `sentinel-sea logs` |

For backups, HTTPS and removing it, see the [README](https://github.com/barrygee/sentinel-sea#everyday-use).
