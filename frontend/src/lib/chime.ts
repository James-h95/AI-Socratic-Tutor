// A short, soft three-note chime for finishing a topic, made with the Web Audio API
// (no sound files, no packages). Students can mute it; the choice is remembered.

const SOUND_KEY = 'socratic-tutor.sound' // "off" = muted

let context: AudioContext | null = null

export function soundOn(): boolean {
  try {
    return localStorage.getItem(SOUND_KEY) !== 'off'
  } catch {
    return true
  }
}

export function setSoundOn(on: boolean) {
  try {
    localStorage.setItem(SOUND_KEY, on ? 'on' : 'off')
  } catch {
    // private mode etc.: the toggle just won't be remembered
  }
}

/**
 * Browsers only allow audio after the user has clicked or typed. Call this from a
 * click/keypress (e.g. pressing Send) so the chime can play when the topic completes
 * a few seconds later, when the tutor's reply arrives.
 */
export function unlockAudio() {
  try {
    context ??= new AudioContext()
    if (context.state === 'suspended') void context.resume()
  } catch {
    context = null // no Web Audio: stay silent
  }
}

export function playChime() {
  if (!soundOn() || !context || context.state !== 'running') return
  const start = context.currentTime + 0.05
  ;[523.25, 659.25, 783.99].forEach((frequency, i) => {
    // C5, E5, G5: a rising major chord, one note after another
    const osc = context!.createOscillator()
    const gain = context!.createGain()
    const t = start + i * 0.14
    osc.type = 'sine'
    osc.frequency.value = frequency
    gain.gain.setValueAtTime(0, t)
    gain.gain.linearRampToValueAtTime(0.08, t + 0.02) // soft: classrooms
    gain.gain.exponentialRampToValueAtTime(0.0001, t + 0.5)
    osc.connect(gain).connect(context!.destination)
    osc.start(t)
    osc.stop(t + 0.55)
  })
}
