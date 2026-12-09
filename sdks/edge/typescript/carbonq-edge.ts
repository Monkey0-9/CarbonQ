/**
 * CarbonQ Edge SDK (TypeScript mirror of carbonq/edge) — Roadmap Issue #4.
 * Dead-reckoning trip vectors + CWAE missingness masks + offline outbox.
 */

export const ACTIVITY_COLUMNS = [
  "km_car",
  "km_metro",
  "km_2w",
  "kwh_elec",
  "food_co2e",
  "waste_kg",
] as const;

export type ActivityChannel = (typeof ACTIVITY_COLUMNS)[number];
export type MissingnessMask = Record<ActivityChannel, boolean>;

export interface GpsPing {
  lat: number;
  lon: number;
  t: number; // epoch seconds, non-decreasing
}

export interface TripVector {
  mode: "car" | "metro" | "two_wheeler";
  km: number;
  avg_velocity_kmh: number;
  idle_minutes: number;
  ping_count: number;
  missingness_mask?: MissingnessMask;
}

const EARTH_RADIUS_KM = 6371.0088;
const IDLE_SPEED_KMH = 3.0;

export function haversineKm(a: GpsPing, b: GpsPing): number {
  const phi1 = (a.lat * Math.PI) / 180;
  const phi2 = (b.lat * Math.PI) / 180;
  const dphi = ((b.lat - a.lat) * Math.PI) / 180;
  const dlambda = ((b.lon - a.lon) * Math.PI) / 180;
  const h =
    Math.sin(dphi / 2) ** 2 + Math.cos(phi1) * Math.cos(phi2) * Math.sin(dlambda / 2) ** 2;
  return 2 * EARTH_RADIUS_KM * Math.asin(Math.sqrt(h));
}

export function vectorizePings(pings: GpsPing[], mode: TripVector["mode"]): TripVector {
  if (pings.length < 2) throw new Error(`Need at least 2 pings (got ${pings.length}).`);
  let km = 0;
  let idleMinutes = 0;
  for (let i = 1; i < pings.length; i++) {
    const dtS = pings[i].t - pings[i - 1].t;
    if (dtS < 0) throw new Error("Ping timestamps must be non-decreasing.");
    const segKm = haversineKm(pings[i - 1], pings[i]);
    km += segKm;
    if (dtS > 0 && (segKm / dtS) * 3600 < IDLE_SPEED_KMH) idleMinutes += dtS / 60;
  }
  const durationH = (pings[pings.length - 1].t - pings[0].t) / 3600;
  return {
    mode,
    km: Math.round(km * 1e4) / 1e4,
    avg_velocity_kmh: durationH > 0 ? Math.round((km / durationH) * 100) / 100 : 0,
    idle_minutes: Math.round(idleMinutes * 100) / 100,
    ping_count: pings.length,
  };
}

export function buildMask(observed: Partial<Record<ActivityChannel, boolean>>): MissingnessMask {
  const mask = {} as MissingnessMask;
  for (const col of ACTIVITY_COLUMNS) mask[col] = observed[col] ?? false;
  return mask;
}

export function validateMask(mask: Record<string, boolean>): MissingnessMask {
  const unknown = Object.keys(mask).filter(
    (k) => !(ACTIVITY_COLUMNS as readonly string[]).includes(k),
  );
  if (unknown.length > 0) throw new Error(`Unknown mask channels rejected: ${unknown}`);
  return buildMask(mask);
}

/** Minimal outbox: array-backed FIFO with ordered, acknowledged flush. */
export class OfflineOutbox {
  private queue: TripVector[] = [];
  enqueue(vec: TripVector): number {
    this.queue.push(vec);
    return this.queue.length;
  }
  pendingCount(): number {
    return this.queue.length;
  }
  async flush(sender: (vec: TripVector) => Promise<void>): Promise<number> {
    let sent = 0;
    while (this.queue.length > 0) {
      const vec = this.queue[0];
      await sender(vec);
      this.queue.shift();
      sent++;
    }
    return sent;
  }
}

export async function postTripBatch(
  baseUrl: string,
  userId: string,
  activityDate: string,
  vectors: TripVector[],
  authToken: string,
): Promise<unknown> {
  if (!authToken) {
    throw new Error("Authorization bearer token is required for postTripBatch");
  }
  const res = await fetch(`${baseUrl}/api/v1/activities/batch`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${authToken}`,
    },
    body: JSON.stringify({ user_id: userId, activity_date: activityDate, trip_vectors: vectors }),
  });
  if (!res.ok) throw new Error(`Batch ingest failed: ${res.status} ${await res.text()}`);
  return res.json();
}
