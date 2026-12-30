export const ITEMS = {
  food: ['Canned food', 'Restores a little health and stamina'], water: ['Bottled water', 'Restores stamina'], meds: ['Medicine', 'Heals 45. The clinic always needs it'], bandage: ['Bandage', 'Heals 25'], insulin: ['Insulin', 'Someone needs this'], cash: ['Cash', ''], ammo: ['Ammunition', ''], fuel: ['Fuel can', 'Refuels a car, or a boat'], parts: ['Machine parts', 'Repairs a car. Needed for the boat engine'], tape: ['Duct tape', 'Trade goods'], rope: ['Rope', 'Trade goods'], bottle: ['Whiskey', 'Dulls the pain, heals 10'], radio: ['Police scanner', 'You hear distress calls sooner'], jacket: ['Heavy jacket', 'Takes the edge off a beating'], vest: ['Body armour', 'Absorbs bullets'],
};
// damage, range, seconds between swings or shots, magazine, spread
export const WEAPONS = { fists: ['Fists', 11, 1.6, .42, 0], knife: ['Kitchen knife', 24, 1.6, .36, 0], bat: ['Baseball bat', 32, 2.1, .6, 0], crowbar: ['Crowbar', 30, 2.0, .52, 0], axe: ['Fire axe', 48, 2.1, .85, 0], pistol: ['9mm pistol', 36, 90, .24, 12, .012], rifle: ['Patrol rifle', 34, 150, .11, 30, .018] };
export const RANKS = [[0, 'Nobody'], [40, 'Survivor'], [110, 'Runner'], [220, 'Fixer'], [380, 'Lieutenant'], [600, 'Boss'], [900, 'King of New York']];
export const rankOf = r => RANKS.filter(x => r >= x[0]).pop()[1];
