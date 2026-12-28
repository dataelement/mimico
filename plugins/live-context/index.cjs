'use strict'

const { randomUUID } = require('node:crypto')

exports.name = 'mimico-live-context'
exports.inject = ['tools', 'tokenMeter']

function status(meter, session) {
  const pressure = meter.contextPressure(session)
  const capacity = Number(process.env.MIMICO_CONTEXT_WINDOW) || pressure.contextWindow
  const output = Number(process.env.MIMICO_MAX_TOKENS)
  const threshold = Number(process.env.MIMICO_COMPACT_AT)
  // Provider pressure describes an earlier input, including cached tokens.
  // The meter reprices the current surface after edits and compaction.
  const estimated = meter.measure(session).totalTokens
  return [
    'Context (tokens)',
    'window ' + (capacity || 'unknown'),
    'max output ' + (output || 'unknown'),
    'input budget ' + (capacity && output ? capacity - output : 'unknown'),
    'auto-compact at ' + (threshold || 'unknown'),
    'last reported prompt incl. cache ' + (pressure.pressureTokens || 'unavailable'),
    'DSH estimate before this receipt ' + estimated,
  ].join(' · ')
}

// Surface positions follow visible order. A replacement's new seq may precede
// older seqs, so slicing the append-only event log would be incorrect.
function edit(session, args) {
  const nodes = session.surface.nodes
  if (!args || typeof args !== 'object' || Array.isArray(args)) throw Error('Expected an object.')
  if (!Object.keys(args).length) {
    return nodes.map(seq => {
      const { type, data } = session.eventAt(seq)
      return `${seq} ${type === 'user/message' ? data.source.kind : type}`
    }).join('\n')
  }
  const { start, end = start, text } = args
  const first = nodes.indexOf(start)
  const last = nodes.indexOf(end)
  if (first < 0 || last < first || typeof text !== 'string' || !text.trim()) {
    throw Error('Use visible start and end in display order and nonempty text.')
  }
  const range = nodes.slice(first, last + 1)
  let pending = 0
  for (const seq of range) {
    const { type, data } = session.eventAt(seq)
    if (type === 'tool/result' && pending > 0) {
      pending--
    } else if (pending || type === 'tool/result') {
      throw Error('Keep calls and results together.')
    } else if (type === 'assistant/message') {
      pending = data.message.content.filter(block => block.type === 'tool-call').length
    } else if (type !== 'user/message' || !['user', 'live-context'].includes(data.source.kind)) {
      throw Error('Keep system and runtime messages unchanged.')
    }
  }
  if (pending) throw Error('Keep calls and results together.')
  const event = session.append('user/message', {
    id: randomUUID(), role: 'user', source: { kind: 'live-context' },
    content: [{ type: 'text', text: '[Agent working notes]\n' + text }],
  }, {
    surfaceOp: { op: 'replace', startSeq: start, endSeq: end },
    sourceEventSeqs: range,
  })
  return `Replaced with note ${event.seq}.`
}

exports.apply = function (ctx) {
  ctx.tools.register({
    name: 'live_context',
    description: 'Call with {} for token limits, usage and visible message IDs in order. Replace start through end (default start) with your own working notes for the next request. Preserve system/runtime messages and include complete tool exchanges only. Original events stay on record.',
    parameters: {
      type: 'object',
      properties: { start: { type: 'integer' }, end: { type: 'integer' }, text: { type: 'string' } },
      additionalProperties: false,
    },
    output: { schema: { type: 'string' }, render: (_, text) => [{ type: 'text', text }] },
    async execute(args, { agent }) {
      const result = edit(agent.session, args)
      return status(ctx.tokenMeter, agent.session) + '\n' + result
    },
  })
}
