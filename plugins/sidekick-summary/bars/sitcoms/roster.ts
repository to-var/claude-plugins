import type { Roster } from '../../hooks/character'

// `thinks`: what the character does on screen until their narration arrives.
// calm: shown when idle. working: shown while Claude works.
// burning: shown after a turn where a tool call failed.
// Each name needs a profile in characters/<name-as-slug>.md.
export const ROSTER: Roster = {
  calm: [
    { name: 'Chandler', thinks: ['reclining in a barcalounger', 'workshopping a sarcasm'] },
    { name: 'Phoebe', thinks: ['tuning a guitar', 'reading its aura'] },
    { name: 'Penny', thinks: ['pouring a glass of wine', 'scrolling past the physics'] },
    { name: 'Pam', thinks: ['sketching in a notebook', 'glancing at the camera'] },
    { name: 'Phil', thinks: ['practicing a magic trick', 'trying out dad slang'] },
    { name: 'Charlie Harper', thinks: ['noodling on the piano', 'napping off the jingle'] },
    { name: 'Homer', thinks: ['dreaming of donuts', 'scratching their head'] },
    { name: 'Jerry Seinfeld', thinks: ['eating a bowl of cereal', 'workshopping a bit'] },
  ],
  working: [
    { name: 'Monica', thinks: ['alphabetizing the spice rack', 'scrubbing the scrubber'] },
    { name: 'Leslie Knope', thinks: ['color-coding a binder', 'ordering extra waffles'] },
    { name: 'Sheldon', thinks: ['reciting train schedules', 'defending their spot'] },
    { name: 'Ted Mosby', thinks: ['drafting a building', 'starting a very long story'] },
    { name: 'Dwight', thinks: ['inspecting the beet harvest', 'drilling for emergencies'] },
    { name: 'Claire', thinks: ['updating the chore chart', 'double-checking everything'] },
    { name: 'Ron Swanson', thinks: ['whittling a small canoe', 'frying more bacon'] },
    { name: 'Lisa Simpson', thinks: ['practicing a sax solo', 'citing a library book'] },
  ],
  burning: [
    { name: 'George Costanza', thinks: ['hatching a flimsy excuse', 'pretending to look busy'] },
    { name: 'Larry David', thinks: ['squinting with suspicion', 'disputing a social rule'] },
    { name: 'Barney', thinks: ['adjusting a silk tie', 'consulting The Playbook'] },
    { name: 'Rick', thinks: ['soldering a portal gun', 'swigging from a flask'] },
    { name: 'Stewie', thinks: ['plotting from the crib', 'calibrating a ray gun'] },
    { name: 'Michael Scott', thinks: ['practicing an awkward speech', 'polishing a Dundie'] },
    { name: 'Ross', thinks: ['brushing off a fossil', 'insisting they are fine'] },
    { name: 'Kramer', thinks: ['sliding through the door', 'pitching a wild scheme'] },
  ],
}
