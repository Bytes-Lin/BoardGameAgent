// 平台网络契约。进入 Pinia 前校验服务端快照，私密字段仅在获得授权时存在。
import { z } from 'zod'

const strings = z.array(z.string())
const textMap = z.record(z.string(), z.string())
export const eventSchema = z.object({
  id: z.string(),
  round: z.number().int().positive(),
  feed: z.enum(['public', 'private', 'channel', 'votes']),
  kind: z.string(),
  text: z.string(),
  round_result: z.object({ title: z.string(), detail: z.string() }).optional(),
  speaker: z.string().optional(),
  question: z.string().optional(),
  votes: textMap.optional(),
  proposal: z.number().int().positive().optional(),
  stage: z.string().optional(),
})
// 公开任务历史只包含队伍和汇总牌数，逐人选项仅用于已封票的组队表决。
const missionSchema = z.object({
  leader: z.string(),
  rejections: z.number(),
  proposal: z.number(),
  team: strings,
  sizes: z.array(z.number()),
  thresholds: z.array(z.number()),
  submitted: z.number().optional(),
  history: z.array(
    z.object({
      round: z.number(),
      team: strings,
      success: z.boolean(),
      success_cards: z.number(),
      fail_cards: z.number(),
    }),
  ),
  proposals: z.array(
    z.object({
      round: z.number(),
      proposal: z.number(),
      team: strings,
      leader: z.string(),
      automatic: z.boolean(),
      approved: z.boolean().optional(),
      votes: textMap.optional(),
      timed_out: strings.optional(),
    }),
  ),
})
export type Mission = z.infer<typeof missionSchema>
export const requestSchema = z.object({
  session: z.string(),
  ticket: z.string(),
  phase: z.string(),
  deadline: z.number(),
  options: z.record(
    z.string(),
    z.union([
      strings.nullable(),
      z.object({
        kind: z.literal('seats'),
        candidates: strings,
        count: z.number().int().positive(),
      }),
    ]),
  ),
  labels: textMap.optional(),
  dialog_title: z.string().optional(),
})
const game = z.object({
  session: z.string(),
  version: z.string(),
  board: z.string(),
  round: z.number().int().positive(),
  phase: z.string(),
  alive: strings.optional(),
  winner: z.string(),
  result_reason: z.string().optional(),
  mission: missionSchema.optional(),
  events: z.array(eventSchema),
  request: requestSchema.nullable(),
  paused: z.boolean(),
  deadline: z.number().optional(),
  remaining: z.number().optional(),
  role: z.string().optional(),
  reveal: textMap.optional(),
  team: strings.optional(),
  team_label: z.string().optional(),
  channel_history_label: z.string().optional(),
  role_details: strings.optional(),
  meeting: z.string().optional(),
  meeting_title: z.string().optional(),
  pending_speakers: strings.optional(),
  finish_hint: z.string().optional(),
  choice_labels: textMap.optional(),
  own_vote: z.string().optional(),
  finished_count: z.number().optional(),
  speaker_count: z.number().optional(),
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
      game_id: z.string(),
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
      z.object({
        name: z.string(),
        faction: z.string(),
        category: z.string().optional(),
      }),
    ),
    boards: z.record(
      z.string(),
      z.object({
        name: z.string(),
        player_count: z.number(),
        role_counts: z.record(z.string(), z.number()),
        victory_policy: z.string().optional(),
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
