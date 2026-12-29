/** Who made TestPilot and how to reach them. The footer and every legal page read from here. */
export const OWNER = {
  name: 'Dhanush Munagala',
  email: 'dhanushmunagala1612@gmail.com',
  linkedin: 'https://www.linkedin.com/in/dhanushmunagala/',
  website: 'https://munagaladhanush.github.io/',
  github: 'https://github.com/munagaladhanush',
  source: 'https://github.com/MunagalaDhanush/testpilot-ai',
  since: 2026,
  updated: 'December 29, 2026',
  version: '2.0.0',
};
export const years = () => { const now = new Date().getFullYear(); return now > OWNER.since ? `${OWNER.since} to ${now}` : String(OWNER.since); };
