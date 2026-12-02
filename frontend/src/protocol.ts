// 平台网络契约。进入 Pinia 前校验服务端快照，私密字段仅在获得授权时存在。
import { z } from 'zod'

const strings = z.array(z.string())
const textMap = z.record(z.string(), z.string())
export const eventSchema = z.object({
  id: z.string(),
  day: z.number(),
  kind: z.string(),
  text: z.string(),
  speaker: z.string().optional(),
  question: z.string().optional(),
  votes: textMap.optional(),
})
export const requestSchema = z.object({
  session: z.string(),
  ticket: z.string(),
  phase: z.string(),
  deadline: z.number(),
  options: z.record(z.string(), strings.nullable()),
})
const game = z.object({
  session: z.string(),
  version: z.string(),
  board: z.string(),
  day: z.number(),
  phase: z.string(),
  alive: strings,
  winner: z.string(),
  events: z.array(eventSchema),
  request: requestSchema.nullable(),
  paused: z.boolean(),
  deadline: z.number().optional(),
  remaining: z.number().optional(),
  role: z.string().optional(),
  reveal: textMap.optional(),
  team: strings.optional(),
  potions: z.object({ antidote: z.boolean(), poison: z.boolean() }).optional(),
  meeting: z.string().optional(),
  pending_wolf_speakers: strings.optional(),
  own_vote: z.string().optional(),
  finished_count: z.number().optional(),
  speaker: z.string().optional(),
  speech_order: strings.optional(),
})
const member = z.object({
  id: z.string(),
  name: z.string(),
  avatar: z.string(),
  ready: z.boolean(),
  bot: z.boolean().optional(),
  personality: z.string().optional(),
  departed: z.boolean(),
  online: z.boolean(),
  muted: z.boolean(),
})
const room = z.object({
  id: z.string(),
  name: z.string(),
  host: z.string(),
  game_id: z.string(),
  board: z.string(),
  capacity: z.number(),
  mode: z.number(),
  members: z.array(member),
  start_warning: z.string().optional(),
  game: game.nullable(),
  social: z.array(
    z.object({ id: z.string(), name: z.string(), text: z.string() }),
  ),
  archives: z.array(
    z.object({
      session: z.string(),
      winner: z.string(),
      names: textMap,
      events: z.array(eventSchema),
    }),
  ),
})
export const stateSchema = z.object({
  me: z.string(),
  profile: z.string(),
  avatar: z.string(),
  ai: z.boolean(),
  room: room.nullable(),
  rooms: z.array(
    z.object({
      id: z.string(),
      name: z.string(),
      board: z.string(),
      capacity: z.number(),
      count: z.number(),
      playing: z.boolean(),
    }),
  ),
})
export const catalogSchema = z.array(
  z.object({
    id: z.string(),
    name: z.string(),
    version: z.string(),
    default_board: z.string(),
    capabilities: z.record(z.string(), z.boolean()),
    documents: strings,
    roles: z.record(
      z.string(),
      z.object({ name: z.string(), faction: z.string(), category: z.string() }),
    ),
    boards: z.record(
      z.string(),
      z.object({
        name: z.string(),
        player_count: z.number(),
        role_counts: z.record(z.string(), z.number()),
        victory_policy: z.string(),
      }),
    ),
  }),
)
export const frameSchema = z.discriminatedUnion('type', [
  z.object({ type: z.literal('CONNECTED') }),
  z.object({ type: z.literal('AUTH'), token: z.string() }),
  z.object({ type: z.literal('ERROR'), message: z.string() }),
  z.object({ type: z.literal('STATE'), data: stateSchema }),
])
export type PlatformState = z.infer<typeof stateSchema>
export type Room = z.infer<typeof room>
export type Game = z.infer<typeof game>
export type Entry = z.infer<typeof catalogSchema>[number]
export type GameEvent = z.infer<typeof eventSchema>
