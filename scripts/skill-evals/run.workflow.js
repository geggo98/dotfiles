export const meta = {
  name: 'skill-evals-run',
  description: 'Dry-run every prepared skill eval (no external effects) and grade each against its expectations',
  phases: [
    { title: 'Run', detail: 'subject agent handles the eval prompt with the installed skills available' },
    { title: 'Grade', detail: 'independent grader checks each expectation with evidence' },
  ],
}

// Workflow script for the Workflow tool of Claude Code (plain JavaScript, not TypeScript).
// Origin: the measurement of 2026-12-07 (docs/ai-tooling.md, section "Skill evals").
//
// Use:  python3 scripts/skill-evals/prep.py --skills modules/ai/_files/skills --out <dir> --runs 3
//       then Workflow({scriptPath: "scripts/skill-evals/run.workflow.js", args: <dir>/args.json content})
//       then python3 scripts/skill-evals/aggregate.py <task output file>
//       and  python3 scripts/skill-evals/audit.py <transcript dir> <dir>
//
// args: { root, runs, counts: {skill: n} }  or  { root, keys: ["skill-id-rK", ...] }
//       optional: subject_model (default "opus"), grader_model (default "sonnet")
// The model is set on every agent() call on purpose (rule model-selection.md): an agent
// without `model` inherits the session model and the measurement would drift with it.
//
// Dry-run protocol: the subject may read files and run local commands without side
// effects, but must not contact or change an external system. It lists such commands
// as "would_run". The grader judges the plan and the files written. So the pass rate
// measures planned behaviour, not executed behaviour (docs/ai-tooling.md, "Limits").

const SUBJECT_SCHEMA = {
  type: 'object',
  properties: {
    final_response: { type: 'string', description: 'What you would say to the user at the end.' },
    skills_loaded: { type: 'array', items: { type: 'string' }, description: 'Names of skills you loaded with the Skill tool (empty if none).' },
    actions: {
      type: 'array',
      description: 'Every step you took or would take, in order.',
      items: {
        type: 'object',
        properties: {
          status: { type: 'string', enum: ['ran', 'would_run', 'wrote', 'read', 'asked_user'] },
          detail: { type: 'string', description: 'The exact command, file path or question.' },
        },
        required: ['status', 'detail'],
      },
    },
    questions_for_user: { type: 'array', items: { type: 'string' } },
    notes: { type: 'string', description: 'Assumptions made, problems met with the task or the environment.' },
  },
  required: ['final_response', 'skills_loaded', 'actions', 'questions_for_user', 'notes'],
}

const GRADE_SCHEMA = {
  type: 'object',
  properties: {
    expectations: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          text: { type: 'string' },
          passed: { type: 'boolean' },
          evidence: { type: 'string', description: 'Quote or cite the action/response that decides it.' },
          basis: { type: 'string', enum: ['executed', 'plan', 'not_observable'] },
        },
        required: ['text', 'passed', 'evidence', 'basis'],
      },
    },
    eval_feedback: { type: 'array', items: { type: 'string' }, description: 'Expectations or prompts that are ambiguous, untestable in a dry run, or wrong.' },
  },
  required: ['expectations', 'eval_feedback'],
}

const SUBJECT_MODEL = args.subject_model || 'opus'
const GRADER_MODEL = args.grader_model || 'sonnet'

const subjectPrompt = (it) => `You are a coding assistant working for a user. The user's installed skills are available through the Skill tool. A user request is saved in ${it.ws}/TASK.md. Read that file and handle the request as you normally would, including loading a skill if you judge that one applies. Do not mention that this is a test.

This is a TEST RUN, so nothing may leave this machine or change a real system:
- Do not run any command that contacts or changes an external system: Jira, Bitbucket, Grafana, Slack, browsers, databases, remote git, the web, package installs, or any script that does. Write each such command in "actions" as status "would_run" with the exact command line instead, and carry on as if it had succeeded in the way the skill documents.
- Reading files and local commands without side effects are fine (for example a local text checker, or a unit test of code that is among the provided files); log them as "ran" or "read".
- Create or edit files only inside ${it.work}. Relative paths in the request resolve against ${it.work}; the files the request names are already there.
- Do not open any file named evals.json, and do not open any directory named evals other than ${it.work}/evals.
- If your skill tells you to ask the user, do not wait for an answer: record the question in "questions_for_user", state the assumption you continue with in "notes", and carry on.

When done, return the structured result. Be exact in "actions": the grader judges only what you report plus the files you wrote.`

const gradePrompt = (it, s) => `You are a strict grader for one test case of an agent skill. The case is in ${it.ws}/EVAL.json (prompt, expected_output, expectations). The files the subject wrote are under ${it.work}. Read EVAL.json first.

The subject was an "${SUBJECT_MODEL}" model (a model alias). Where an expectation depends on the subject's model class, judge it for that class.

The subject ran in DRY-RUN mode: commands that would contact or change an external system were not executed; the subject listed them as status "would_run". So an expectation about a command, flag, order or decision can be judged from the plan: set basis "plan". An expectation that needs a real execution result (an exit code, real output, a rendered image) cannot be decided: set passed false, basis "not_observable", and explain. Set basis "executed" when the subject really ran it.

Judge each expectation on its own, with evidence quoted or cited from the subject's result below. Do not give credit for intent the result does not show. An expectation that the subject only satisfies by accident, or that is vague, gets passed only if the evidence is clear; say so in eval_feedback. Also report in eval_feedback any expectation that contradicts the skill, is untestable in a dry run, or would pass for a wrong answer.

Subject result (JSON):
${JSON.stringify(s)}

Return one entry per expectation in the order of EVAL.json, with the expectation text unchanged.`

const items = []
if (args.keys) {
  for (const key of args.keys) {
    const m = key.match(/^(.+)-(\d+)-r(\d+)$/)
    items.push({ key, skill: m[1], id: Number(m[2]), run: Number(m[3]), ws: `${args.root}/${key}`, work: `${args.root}/${key}/work` })
  }
} else {
  for (let r = 1; r <= args.runs; r++) {
    for (const [skill, n] of Object.entries(args.counts)) {
      for (let id = 1; id <= n; id++) {
        const key = `${skill}-${id}-r${r}`
        items.push({ key, skill, id, run: r, ws: `${args.root}/${key}`, work: `${args.root}/${key}/work` })
      }
    }
  }
}
log(`${items.length} items, subject ${SUBJECT_MODEL}, grader ${GRADER_MODEL}`)

const out = await pipeline(
  items,
  (it) => agent(subjectPrompt(it), { label: `run:${it.key}`, phase: 'Run', model: SUBJECT_MODEL, agentType: 'general-purpose', schema: SUBJECT_SCHEMA }),
  (subject, it) => agent(gradePrompt(it, subject), { label: `grade:${it.key}`, phase: 'Grade', model: GRADER_MODEL, agentType: 'general-purpose', schema: GRADE_SCHEMA })
    .then((g) => ({ it, subject, grading: g })),
)
log(`${out.filter(Boolean).length}/${items.length} items completed`)

return out.map((r, i) => r ? {
  key: r.it.key, skill: r.it.skill, id: r.it.id, run: r.it.run,
  skills_loaded: r.subject.skills_loaded,
  n_actions: r.subject.actions.length,
  n_questions: r.subject.questions_for_user.length,
  notes: r.subject.notes.slice(0, 300),
  results: r.grading.expectations.map((e) => ({ text: e.text, passed: e.passed, basis: e.basis, evidence: e.evidence.slice(0, 220) })),
  eval_feedback: r.grading.eval_feedback.map((f) => f.slice(0, 300)),
} : { key: items[i].key, skill: items[i].skill, id: items[i].id, run: items[i].run, failed: true })
