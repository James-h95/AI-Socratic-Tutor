import type { RookieStage } from './api'

export type PatPose = 'wave' | 'thinking' | 'puzzled' | 'celebrating'

type PoseState = {
  hasAttempt: boolean
  busy: boolean // a turn is in progress (Pat is working on a reply)
  stage: RookieStage | undefined
  justEarned: string | null // set by the `star` event, cleared ~2.5 s later
  studentReplies: number // the student's saved replies in this attempt
}

/**
 * Which portrait to show, from state the Rookie screen already has. First match wins:
 *   celebrating  a star is being awarded (beats thinking), or the challenge is done
 *   wave         "Meet the Rookie" and Pat's opening (the student hasn't replied yet)
 *   thinking     Pat is working on a reply, or has asked the new-example question
 *   puzzled      Pat has replied and still needs the student to explain their reasoning
 */
export function patPose({ hasAttempt, busy, stage, justEarned, studentReplies }: PoseState): PatPose {
  if (justEarned || stage === 'done') return 'celebrating'
  if (!hasAttempt || studentReplies === 0) return 'wave'
  if (busy || stage === 'apply') return 'thinking'
  return 'puzzled'
}
