# Christopher: how it is built

## GPS and route comparison

The truck's tracker runs on Skydata's SkyGlobal platform ([SkyGlobal GPS](https://skydatalatam.com/servicios/skyglobal-gps/)). Skydata offers an API at acceso.skydatalatam.com/api and a webhook option, which it calls Opción B, that posts every event to an address Mansa provides as it happens. The webhook is the chosen route: it needs no new hardware and no server for the tracker.

| Way to get the data | What the agent receives | Live |
| --- | --- | --- |
| Skydata's webhook. This is the chosen route | Every position as the tracker reports it, plus ignition on and off, entering and leaving a marked place, and odometer changes | Yes |
| Skydata's API | The truck's current state, the day's stops and trips, engine times and triggered alerts. It also registers the webhook | On request |
| A second tracker, the Teltonika FMC920, reporting to a Traccar server that Mansa runs. This is the fallback | Raw positions as the tracker sends them | Yes |
| SkyGlobal's scheduled reports, sent by email | The day's routes and stops | No, the next day |

SkyGlobal already raises alerts for route deviation, idling and unauthorized stops, so a first version can read those alerts before it computes its own.

How the comparison works:

1. Before departure, the agent asks a traffic-aware routing service for the planned route line and the expected drive time between stops.
2. During the day, it compares each GPS position with that line. A position far from the line for several minutes is a detour.
3. At each stop, it compares the time on site with the standard assembly time for that order.
4. It asks the routing service again when a leg runs long, so a traffic jam is not counted as a driver delay.
5. Exceptions go to the coordinator as they happen. The weekly scorecard uses the totals.

Waze gives ETA and route data only to approved partners, through a mobile SDK ([Waze Transport SDK](https://developers.google.com/waze/intro-transport)). Google's Routes API returns a traffic-aware duration and route line to any developer with a key, and takes its place here ([Routes API](https://developers.google.com/maps/documentation/routes/compute_route_directions)).

## Setup: Skydata live feed

Skydata posts each event from the truck's tracker to an address Mansa provides: one HTTP POST per event, with a JSON body. The agent service receives them, stores them and turns them into delivery facts.

**What arrives**. Skydata calls each kind of event a data pack, and an endpoint receives only the packs it is registered for:

| Pack | Event | Its fields | The agent uses it for |
| --- | --- | --- | --- |
| 1 | Position, sent each time the tracker reports | `lat`, `lng`, `speed` in km/h, `direction` in degrees, `altitude` | Where the truck is, arrivals and departures, detours, speeding |
| 3 | Ignition, sent when the engine is switched on or off | `state`: 1 is on, 0 is off | Engine running while parked at a stop, first start and last stop of the day |
| 21 | Object entered or exited. An object is a place drawn on Skydata's map | `object_id`, `object_name`, `type` (enter or exit), `lat`, `lng` | The exact time the truck leaves and returns to Bodega Mañanitas and the showroom |
| 26 | Odometer, sent when it changes | `odometer` in metres, with the manual entry and the GPS distance since that entry | Kilometres per route and per day, for delivery cost and the express price |
| 22 | Driving behaviour, optional | `type` (acceleration, braking, cornering, crash), `value` | Harsh driving counts for the crew scorecard |
| 55 | Temperature | `tank_id`, `value` | Nothing. Leave it out of the registration |

Every event also carries `id` (unique per event), `car_id` (Skydata's own vehicle number, not the plate), `device_id`, `company_id`, and `gmt`, the time in UTC written as `YYYY-MM-DD HH:MM:SS`.

**Steps.**

1. **Create two API keys.** A company administrator creates them in SkyGlobal. The setup key has access to all vehicles, which registering a webhook requires; Gabriel uses it once and keeps it. The agent's key is limited to the read calls in the table below. The API can also switch the truck's relay and send commands to the tracker, and the agent's key leaves those actions out. Send the key in the `key` header, not in the address, so it stays out of logs.
2. **Find the truck.** `GET unit/list.json` returns every vehicle with its `unit_id`, plate (`number`), position and state. Save the truck's `unit_id` on its record in Odoo, with its plate and capacity. The webhook calls the same vehicle `car_id`: check that the two numbers match on the first event.
3. **Create the endpoint.** A public HTTPS address on the agent service, for example `https://agents.mansafurniture.com/hooks/skydata/<long-random-key>`. It accepts POST with JSON and answers at once with HTTP 200 and the body `{"status":"ok"}`. Skydata sends one event at a time and waits for that answer before it sends the next, so the endpoint saves the event and replies before doing any other work.
4. **Protect it.** Skydata's push documentation shows no signature and no secret header, so the long random key in the address is the protection, over HTTPS only. Drop any event whose `company_id` or `car_id` is not Mansa's.
5. **Store every event as it comes.** One table of raw events keyed by `id`, so an event delivered twice is kept once. `pack_id` says which kind of event it is. Keep `gmt` in UTC and convert to Panama time, five hours behind, only when showing it.
6. **Mark the fixed places.** `POST object/save.json` draws an object, a polygon in WKT format, around Bodega Mañanitas and around the showroom. Pack 21 then reports each time the truck enters or leaves them.
7. **Register the endpoint.** `GET data_forward/list_packs.json` lists the packs Mansa's account can receive. `POST data_forward/save.json` registers the address for the truck with packs 1, 3, 21 and 26, as shown below. If either call answers with error 1013 or 1015, the account lacks the access or the feature, and Skydata registers the endpoint instead. On the first day, count the events per hour and compare the positions with the SkyGlobal screen.
8. **Turn positions into delivery facts.** Each address in the day's plan is geocoded once. The truck has arrived when it stays within about 100 metres of the address, almost stopped, for two minutes. It has left when it moves out of that circle. Both times are written on the delivery in Odoo.
9. **Switch on the live tasks:** late alerts, the arrival estimate for the client, the detour check against the planned route, time on site against the assembly standard, and kilometres per route.
10. **Watch the feed.** If no position arrives for 10 minutes during a route, the agent asks `unit/list.json` for the truck's state. A state of `nodata` or `nogps` means the tracker itself is silent, and the agent tells the coordinator. `data_forward/list.json` shows how many events wait in Skydata's queue. Skydata keeps undelivered events for 12 hours, up to 100,000 of them, and resends them when the endpoint answers again.
11. **Close the day from the API.** After the last delivery, `route/list.json` returns Skydata's own list of the day's stops and trips. The agent matches each stop to a delivery, checks its live arrival and departure times against it, and fills anything the feed missed.

The registration call, sent once with the setup key:

```http
POST https://acceso.skydatalatam.com/api/v1/data_forward/save.json
key: <setup key>
Content-Type: application/json

{
  "data": { "url": "https://agents.mansafurniture.com/hooks/skydata/<long-random-key>" },
  "unit_ids": [<the truck's unit_id>],
  "packs": [1, 3, 21, 26]
}
```

Its answer carries the endpoint's `id`. Sending the same call again with that `id` changes the address or the packs.

**Where it runs.** The endpoint belongs to the agent service. Until that service exists, a single route on Vercel writing to Postgres is enough, since one truck sends a few thousand events a day at most.

**The API calls the agent makes.** The webhook carries the live feed. The API answers questions on request, closes each day and registers the webhook. Every call starts with `https://acceso.skydatalatam.com/api/v1/`.

| Call | When | What comes back |
| --- | --- | --- |
| `GET unit/list.json` with `unit_id` | On demand, and when the feed goes quiet | Position, speed, state (`driving`, `standing`, `nodata`, `nogps`), how long the truck has been in that state, and the time of its last report |
| `GET route/list.json` with `unit_id`, `from`, `till`, `include[]=decoded_route` | End of each day, and after a gap in the feed | The day's stops and trips in order, each with start and end time, address and coordinates. Each trip adds its distance, average and top speed, and the track point by point |
| `GET unit_data/ignitions.json` with `unit_id`, `from`, `till` | End of each day | Every period the engine was on |
| `GET unit_data/history_point.json` with `unit_id`, `datetime`, `include[]=position` | Per item | Where the truck was at a given moment, for example when the crew marked a delivery as done |
| `GET alert/list.json` with `from`, `till`, `unit_id[]`, `include[]=address` | End of each day | Alerts that SkyGlobal raised, such as speeding or a power cut. Alerts do not travel through the webhook |
| `GET object/list.json`, `POST object/save.json` | Setup, and when a fixed place changes | The places drawn on the map, with their ids |
| `GET data_forward/list.json` | Every few minutes during a route | The registered endpoint and the number of events waiting in its queue |

Dates in a request are ISO 8601 in UTC, such as `2026-12-15T13:00:00Z`, and one request covers at most 31 days. Skydata allows 5 requests at the same time, so the agent sends them one after another. An error comes back as `{"error":{"code":1011,"msg":"..."}}`: 1011 means the request limit was reached, 1005 that the key was not found.

The documentation at [acceso.skydatalatam.com/api](https://acceso.skydatalatam.com/api/) matches the public API of Mapon at [mapon.com/api](https://mapon.com/api), which suggests SkyGlobal runs on Mapon's fleet platform. Mapon's examples should then apply.

**Worth adding later:**

- **A live map link for the client.** `POST tracking/create.json` creates a link that shows the truck between two times, and it can switch itself off when the truck enters a given object. The agent could send it with the "we are on our way" message, limited to the last leg so it shows no other client's address. The call returns the link's id only, so the full web address has to come from Skydata.
- **Routes on the driver's phone.** The `routeplanning` calls create a route with its stops, optimise it and send it to the driver app. Packs 502 to 504 then report each new arrival estimate, each stop's status and each photo. This may need a paid add-on.
- **Harsh driving per trip.** `include[]=behaviour_data` on `route/list.json` adds counts of harsh braking, acceleration and cornering.

**To confirm with Skydata:**

- [ ] How often does the tracker report while moving and while stopped?
- [ ] Can Mansa's administrator create API keys in SkyGlobal, or does Skydata issue them?
- [ ] Is the webhook, which the API calls data forwarding, included in Mansa's plan, and does it have a cost?
- [ ] From which addresses does Skydata send the events, so the endpoint can accept only those?
- [ ] What is the full web address of a tracking link, given its id?

## Fallback: own tracker, SIM and Traccar server

This route is on hold now that Skydata offers a live feed. It stays as the fallback if that feed proves too slow, unreliable or costly: a Teltonika FMC920 that reports to a Traccar server Mansa runs.

| Item | What to get | Note |
| --- | --- | --- |
| Tracker | Teltonika FMC920, LATAM version, "Device Only" option ([listing](https://xgpstrackers.com/products/teltonika-fmc920-fleet-management-gps-tracker)) | $68 plus shipping. Unlocked for your own SIM and platform. Runs on 10 to 30 V |
| SIM | Micro-SIM with a data plan and SMS, from +Móvil or Tigo | Tigo's LTE needs Band 28 ([Tigo](https://ayuda.tigo.com.pa/hc/es/articles/4426455590803-Red-Tigo-LTE)), which the LATAM version covers ([quick manual](https://wiki.teltonika-gps.com/images/9/92/Quick-manual-FMC920.pdf)) |
| Fuse | Inline fuse holder with a 3 A fuse | The rating Teltonika recommends |
| Server | Traccar on a small Linux server with a public address | The software is free. A hosted account starts at $9.95 a month ([pricing](https://www.traccar.org/pricing/)) |
| Laptop | Windows x64 laptop and a micro-USB cable | For the Teltonika driver and Configurator |

1. **Install Traccar.**
   - Run Traccar's Docker Compose install on the server ([install guide](https://www.traccar.org/install-vps/)). The web interface answers on port 8082.
   - Open it and register at once: the first user to register becomes the admin ([quick start](https://www.traccar.org/quick-start/)).
   - Open TCP port 5027 in the firewall. Traccar listens there for Teltonika trackers.
   - Serve the web interface over HTTPS ([secure connection guide](https://www.traccar.org/secure-connection/#docker-compose)).
2. **Order the tracker and get the SIM.**
   - At the carrier store, ask for the APN name, and its user and password if there are any.
   - Put the SIM in a phone first and turn off its PIN lock.
   - Prefer a plan that renews by itself. A prepaid line that runs out makes the truck go dark.
3. **Configure the tracker before it goes in the truck** ([first start guide](https://wiki.teltonika-gps.com/view/FMC920_First_Start)).
   - With power disconnected, open the case and insert the SIM, cut corner toward the slot.
   - Install the Teltonika COM driver and Configurator on the laptop. Power the tracker with 10 to 30 V, then connect the USB cable.
   - GPRS tab: enter the APN, then the server Domain (the Traccar address), Port 5027 and Protocol TCP ([GPRS settings](https://wiki.teltonika-gps.com/view/FMC920_GPRS_settings)).
   - Data Acquisition tab, Moving: lower Min Period from its default of 300 seconds to about 30, so detours show clearly.
   - System tab, on a 24 V truck: set Ignition Source to DIN 1 only ([system settings](https://wiki.teltonika-gps.com/view/FMC920_System_settings)). The default reads any supply between 13.2 and 30 V as engine on, and a 24 V truck is always in that range.
   - Press "Save to device". Nothing applies before that.
   - In Traccar, add a device with the tracker's IMEI as its identifier. It should come online within minutes.
4. **Install it in the truck.**
   - Check whether the truck is 12 V or 24 V. Two batteries wired in series means 24 V. Both work without a converter.
   - Disconnect the battery negative, then connect the three wires in the table below.
   - On a 24 V truck, connect red and black across both batteries, never to the cable that joins them.
   - Never take power from the truck's computers or control units.
   - Mount the tracker behind the dashboard, close to the windshield, sticker side facing the sky with no metal above it, and out of the driver's reach. Fix it and its wires with zip ties.
5. **Test.**
   - The LEDs blink once power is on.
   - The truck appears on Traccar's map with a fresh position.
   - Turning the key on and off changes the ignition status in Traccar.
   - A short drive draws a track that follows the streets.
6. **Connect the operations agent.**
   - In Traccar, create a second user for the agent that is not an admin and sees only the truck. Generate a token for it in the web app.
   - The agent service reads positions through Traccar's API with that token ([Traccar API](https://www.traccar.org/traccar-api/)).
   - Add a Google Maps Platform key for the Routes API, which supplies the planned route and expected times.
   - Run the new feed next to Skydata for two weeks before the scorecard relies on it.

Wiring, from Teltonika's guide. An auto electrician can do step 4 from this table.

| Wire | Connect it to |
| --- | --- |
| Red, power | Battery positive, or the main power cable in the fuse box, through the 3 A fuse |
| Black, ground | Battery negative, or a factory ground point on the frame with the paint scraped off |
| Yellow, ignition (DIN 1) | A wire that has power with the key on, keeps it while the engine runs, and loses it with the key off. Not the accessory wire |
| Grey and white | Nothing. Tape the ends. They serve a fuel gauge and an engine cut-off relay |

## Fallback: deploying Traccar at traccar.mansafurniture.com

Traccar runs with Docker on one AWS Lightsail instance (Linux, 2 GB), about $12 a month, created by a small Terraform project. The login portal and the API for the operations agent are both served from https://traccar.mansafurniture.com.

**Terraform project.** One repository holds the whole deployment, so `terraform apply` builds or rebuilds it without manual server work. It creates:

- The Lightsail instance, with a static IP attached so the address never changes.
- The firewall rules: ports 22, 80, 443 and 5027.
- A first-boot script that installs Docker and starts the Compose stack: Traccar, its MySQL database, and Caddy for HTTPS.

Caddy serves the login portal and the API at https://traccar.mansafurniture.com, and the tracker reports to the same name on port 5027. Passwords are passed in as Terraform variables and stay out of the repository. Three things stay manual: the DNS record pointing to the static IP, registering the admin user, and creating the API token for the operations agent. The numbered steps below are what the project automates, and they double as the checklist for writing it.

| Need | Choice | Why |
| --- | --- | --- |
| Host | An AWS Lightsail instance, which is a basic cloud server (VPS) at a fixed monthly price | The tracker connects over a raw TCP port that stays open all day, which serverless hosts like Vercel do not offer |
| Size | 1 vCPU, 2 GB RAM, 50 GB disk, about $12 a month | Traccar's maintainer advises at least 1 GB for a few devices ([forum](https://www.traccar.org/forums/topic/system-requirements-for-traccar-and-scaleability/)). With MySQL on the same machine, 2 GB leaves headroom. The $6, 1 GB size can work with swap enabled |
| Database | The MySQL container in Traccar's own Compose file | Traccar's built-in default database is not meant for production ([Docker page](https://www.traccar.org/docker/)). Supabase is not needed |
| HTTPS | Caddy, as a second container | It fetches and renews the certificate by itself ([secure connection guide](https://www.traccar.org/secure-connection/)) |

1. **Create the server.** Ubuntu LTS, in a US region. Add your SSH key and note the public IP address.
2. **Point the domain.** Where mansafurniture.com's DNS is managed, add an A record: name `traccar`, value the server's IP.
3. **Set the firewall.** Allow only ports 22 (SSH), 80 and 443 (web), and 5027 (the tracker). Port 8082 stays closed to the outside.
4. **Install Traccar.** Run the five commands in Traccar's install guide: Docker, the data folders, the Compose file with MySQL, and start ([install guide](https://www.traccar.org/install-vps/)).
5. **Trim the ports.** In `/opt/traccar/compose.yaml`, publish only 5027 for devices, not the whole 5000 to 5300 range. This saves memory.
6. **Add HTTPS.** Create the Caddyfile with `traccar.mansafurniture.com` proxying to `traccar:8082`, append the Caddy service to the Compose file, and run `docker compose up -d` again. The steps are in the secure connection guide.
7. **Register the admin.** Open https://traccar.mansafurniture.com and register at once. The first user becomes the admin. Then turn off open registration in the server settings.
8. **Create the agent's access.** Add a second user that is not an admin, give it the truck only, and generate its token in the web app.
9. **Turn on backups.** Enable the provider's weekly snapshots for the server.

What each party uses once it is running:

| Who | Address | Access |
| --- | --- | --- |
| Gabriel and the coordinator | https://traccar.mansafurniture.com | Login with email and password |
| Operations agent | https://traccar.mansafurniture.com/api | Bearer token of the agent's user ([Traccar API](https://www.traccar.org/traccar-api/)) |
| The tracker | traccar.mansafurniture.com, TCP port 5027 | Recognized by its IMEI |
