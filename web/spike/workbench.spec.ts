import { expect, test, type Locator, type Page } from '@playwright/test';

const graph = (page: Page) => page.getByRole('region', { name: 'Graph tool' });
const finder = (page: Page) => page.getByRole('region', { name: 'Ingredient tool' });
const workspace = (page: Page) => page.getByRole('navigation', { name: 'Workspace tools' });
const size = (page: Page) => page.evaluate(() => window.graphProbe?.size());
const drawn = (page: Page) => page.evaluate(() => window.graphProbe?.drawn());
const point = (page: Page, id: string) => page.evaluate((id) => window.graphProbe!.point(id), id);

async function dragVertically(page: Page, grip: Locator, dy: number) {
  const { x, y, width, height } = (await grip.boundingBox())!;
  await page.mouse.move(x + width / 2, y + height / 2);
  await page.mouse.down();
  await page.mouse.move(x + width / 2, y + height / 2 + dy, { steps: 8 });
  await page.mouse.up();
}

async function artworkOverlap(page: Page) {
  return page.evaluate(() => {
    const boxes = window.graphProbe!.nodeBounds();
    return boxes.some((a, i) => boxes.slice(i + 1).some((b) =>
      a.x1 < b.x2 && b.x1 < a.x2 && a.y1 < b.y2 && b.y1 < a.y2));
  });
}

async function clickNode(page: Page, id: string, multi = false) {
  const { x, y } = await point(page, id);
  if (multi) await page.keyboard.down('Control');
  await page.mouse.click(x, y);
  if (multi) await page.keyboard.up('Control');
}

test.beforeEach(async ({ page }) => {
  await page.goto('/');
  await expect(graph(page)).toBeVisible();
  await expect(finder(page)).toBeVisible();
  await expect.poll(() => size(page)).toMatchObject({ width: expect.any(Number), height: expect.any(Number) });
});

test('links local picks without stealing focus, and handles canvas multi-select and edge filters', async ({ page }, info) => {
  const input = finder(page).getByRole('searchbox');
  await input.fill('0003365D');
  const apple = finder(page).locator('.ingredients').getByRole('button', { name: /Apple/ });
  await apple.focus();
  await apple.press('Enter');
  await expect(apple).toBeFocused();
  await expect(graph(page)).toContainText('1 selected: Apple');
  await expect.poll(() => drawn(page)).toBeGreaterThan(0);
  const canvas = (await graph(page).getByLabel('Interactive ingredient graph').boundingBox())!;
  await page.mouse.click(canvas.x + 5, canvas.y + 5);
  await expect.poll(() => drawn(page)).toBe(0);
  await expect(apple).toHaveAttribute('aria-pressed', 'false');
  await clickNode(page, '0003365D');
  await clickNode(page, '00033674', true);
  await expect(graph(page)).toContainText('2 selected: Apple, Flour');
  await clickNode(page, '00033674', true);
  await expect(graph(page)).toContainText('1 selected: Apple');
  await page.screenshot({ path: info.outputPath('neighborhood.png') });
  await page.getByRole('checkbox', { name: 'Link ingredient selections' }).uncheck();
  await input.fill('Nirnroot');
  await finder(page).getByRole('button', { name: /Nirnroot/ }).click();
  await expect(graph(page)).toContainText('1 selected: Apple');
  const effect = graph(page).getByRole('searchbox', { name: 'Edge effect query' });
  const applePoint = await point(page, '0003365D');
  await effect.fill('id:REFA');
  await expect.poll(() => drawn(page)).toBe(42);
  expect(await point(page, '0003365D')).toEqual(applePoint);
  await graph(page).getByLabel('Edges', { exact: true }).selectOption('all');
  await expect.poll(() => drawn(page)).toBe(903); // 43 distinct contributors, C(43, 2).
  await effect.fill('');
  await expect.poll(() => drawn(page)).toBe(5196);
  await page.screenshot({ path: info.outputPath('whole-graph.png') });
});

test('searches effect names, scopes graph nodes and swaps edge query modes', async ({ page }, info) => {
  await finder(page).getByRole('searchbox').fill('"Mandrake Root" OR "Nirnroot"');
  await expect(finder(page)).toContainText('2 results');
  await workspace(page).getByRole('button', { name: 'Effect Filter' }).click();
  const effects = page.getByRole('region', { name: 'Effect filter tool' });
  const search = effects.getByRole('searchbox', { name: 'Find effect names' });
  await search.fill('restore fatigue');
  await effects.getByRole('checkbox', { name: 'Restore Fatigue', exact: true }).check();
  await search.fill('damage health');
  await effects.getByRole('checkbox', { name: 'Damage Health', exact: true }).check();
  await expect(effects).toContainText('13 matching ingredients');
  await effects.getByRole('checkbox', { name: 'Show only matches in graph' }).check();
  await expect(graph(page)).toContainText('13 / 173 ingredients');
  const nodes = await page.evaluate(() => window.graphProbe!.visibleNodes());
  expect(nodes).toHaveLength(13);
  expect(nodes).toContain('0003365D');
  await expect(effects.getByRole('button', { name: /Pear / })).toBeVisible();
  await expect(effects.getByRole('button', { name: /Flour / })).toHaveCount(0);
  await effects.getByRole('button', { name: 'Query syntax' }).click();
  await expect(effects.getByRole('searchbox', { name: 'Ingredient effect query' })).toHaveValue('"id:REFA" AND "id:DGHE"');
  await expect(effects).toContainText('13 matching ingredients');

  const edgeFilter = graph(page).getByRole('region', { name: 'Graph edge filter' });
  await graph(page).getByLabel('Edges', { exact: true }).selectOption('all');
  await edgeFilter.getByRole('searchbox', { name: 'Edge effect query' }).fill('"Restore Fatigue" AND "Damage Health"');
  await expect.poll(() => drawn(page)).toBe(156);
  const colors = await page.evaluate(() => Object.values(window.graphProbe!.colors()));
  expect(new Set(colors).size).toBe(2);
  await page.screenshot({ path: info.outputPath('effect-filter.png') });
  await edgeFilter.getByRole('button', { name: 'Checkboxes' }).click();
  await edgeFilter.getByRole('searchbox', { name: 'Find effect names' }).fill('restore fatigue');
  await edgeFilter.getByRole('checkbox', { name: 'Restore Fatigue', exact: true }).check();
  await expect.poll(() => drawn(page)).toBe(78);
  await edgeFilter.getByRole('button', { name: 'Query syntax' }).click();
  const edgeQuery = edgeFilter.getByRole('searchbox', { name: 'Edge effect query' });
  await expect(edgeQuery).toHaveValue('"id:REFA"');
  await expect.poll(() => drawn(page)).toBe(78);
  await edgeQuery.fill('NOT (');
  await expect(graph(page).getByRole('alert')).toBeVisible();
  await expect.poll(() => drawn(page)).toBe(0);
  await effects.getByRole('button', { name: 'Checkboxes' }).click();
  await effects.getByRole('combobox', { name: 'Match checked effects' }).selectOption('any');
  await expect(effects).toContainText('76 matching ingredients');
  await expect(graph(page)).toContainText('76 / 173 ingredients');
  await effects.getByRole('button', { name: 'Query syntax' }).click();
  await expect(effects.getByRole('searchbox', { name: 'Ingredient effect query' })).toHaveValue('"id:REFA" OR "id:DGHE"');
  await effects.getByRole('button', { name: 'Checkboxes' }).click();
  await effects.getByRole('button', { name: 'Remove Restore Fatigue' }).click();
  await effects.getByRole('button', { name: 'Remove Damage Health' }).click();
  await effects.getByRole('button', { name: 'Query syntax' }).click();
  await expect(effects.getByRole('searchbox', { name: 'Ingredient effect query' })).toHaveValue('');
  await expect(effects).toContainText('173 matching ingredients');
  await expect.poll(() => page.evaluate(() => window.graphProbe!.visibleNodes().length)).toBe(173);
});

test('collapses the title and resizes scrollable details and graph filter panes', async ({ page }) => {
  const initial = (await size(page))!.height;
  await workspace(page).getByRole('button', { name: 'Hide title' }).click();
  await expect(page.getByRole('heading', { name: 'Alchemy Workbench' })).toBeHidden();
  await expect(workspace(page).getByText('Full information', { exact: true })).toBeVisible();
  await expect.poll(async () => (await size(page))!.height).toBeGreaterThan(initial + 40);
  await workspace(page).getByRole('button', { name: 'Show title' }).click();
  await expect(page.getByRole('heading', { name: 'Alchemy Workbench' })).toBeVisible();

  await finder(page).getByRole('button', { name: /Apple .*0003365D/ }).click();
  const details = finder(page).getByRole('region', { name: 'Selected ingredient details' });
  const detailsBody = details.locator('.subpane-body');
  await dragVertically(page, details.getByRole('separator', { name: 'Resize ingredient details' }), 220);
  const shortDetails = (await details.boundingBox())!.height;
  expect(shortDetails).toBeLessThan(85);
  const scroll = await detailsBody.evaluate((body) => {
    body.scrollTop = body.scrollHeight;
    return body.scrollTop;
  });
  expect(scroll).toBeGreaterThan(70);
  await details.getByRole('button', { name: 'Details: Apple' }).click();
  await expect(detailsBody).toBeHidden();
  await details.getByRole('button', { name: 'Details: Apple' }).click();
  expect((await details.boundingBox())!.height).toBe(shortDetails);
  await details.getByRole('separator').press('ArrowUp');
  expect((await details.boundingBox())!.height).toBeGreaterThan(shortDetails);

  const filter = graph(page).getByRole('region', { name: 'Filter edges by shared effects' });
  const grip = filter.getByRole('separator', { name: 'Resize edge filter' });
  await grip.press('Home');
  expect((await filter.boundingBox())!.height).toBeLessThan(85);
  const canvas = graph(page).getByLabel('Interactive ingredient graph');
  const largeCanvas = Math.round((await canvas.boundingBox())!.height);
  await dragVertically(page, grip, 130);
  expect((await filter.boundingBox())!.height).toBeGreaterThan(160);
  await expect.poll(async () => (await size(page))!.height).toBeLessThan(largeCanvas - 85);
  await filter.getByRole('button', { name: 'Filter edges by shared effects' }).click();
  await expect(filter.getByRole('searchbox')).toBeHidden();
  expect(await artworkOverlap(page)).toBe(false);
});

test('keeps graph icons separated and moves effect chips below the picker only when needed', async ({ page }, info) => {
  // Mount against a shallow canvas (the old grid derived row spacing from canvas height).
  await page.setViewportSize({ width: 1360, height: 560 });
  await page.reload();
  await expect(graph(page)).toBeVisible();
  expect(await artworkOverlap(page)).toBe(false);
  const editor = graph(page).getByRole('region', { name: 'Graph edge filter' });
  await editor.getByRole('button', { name: 'Checkboxes' }).click();
  const search = editor.getByRole('searchbox', { name: 'Find effect names' });
  const list = editor.locator('.effect-choices');
  const width = (await search.boundingBox())!.width;
  expect(width).toBeLessThan(300);
  expect((await list.boundingBox())!.width).toBeCloseTo(width, 0);
  await search.fill('deadly poison');
  await expect(editor.getByRole('checkbox', { name: 'Deadly Poison', exact: true })).toBeVisible();
  await search.fill('restore intelligence');
  const longest = list.getByText('Restore Intelligence', { exact: true });
  await expect(longest).toBeVisible();
  expect(await longest.evaluate((name) => name.getBoundingClientRect().height)).toBeLessThan(25);
  await search.fill('fortify intelligence');
  await editor.getByRole('checkbox', { name: 'Fortify Intelligence', exact: true }).check();
  const chips = editor.getByRole('group', { name: 'Checked effects' });
  await expect(chips).toBeVisible();
  expect((await search.boundingBox())!.width).toBeCloseTo(width, 0);
  expect((await chips.boundingBox())!.x).toBeGreaterThan((await search.boundingBox())!.x + width);
  expect(await artworkOverlap(page)).toBe(false);
  await page.screenshot({ path: info.outputPath('compact-effect-picker.png') });
  await page.setViewportSize({ width: 620, height: 780 });
  await expect.poll(async () => (await chips.boundingBox())!.y - (await list.boundingBox())!.y - (await list.boundingBox())!.height)
    .toBeGreaterThan(0);
  expect(await artworkOverlap(page)).toBe(false);
});

test('resizes, floats, stacks, restores, closes and reopens the renderer', async ({ page }) => {
  const actions = workspace(page);
  const initial = (await size(page))!;
  const sash = page.locator('.dv-sash.dv-enabled').first();
  const rect = (await sash.boundingBox())!;
  await page.mouse.move(rect.x + rect.width / 2, rect.y + rect.height / 2);
  await page.mouse.down();
  await page.mouse.move(rect.x + rect.width / 2 + 120, rect.y + rect.height / 2, { steps: 8 });
  await page.mouse.up();
  await expect.poll(async () => (await size(page))!.width).toBeLessThan(initial.width - 80);

  await finder(page).getByRole('searchbox').fill('Nirnroot');
  await finder(page).getByRole('button', { name: /Nirnroot/ }).click();
  await actions.getByRole('button', { name: 'Float graph' }).click();
  await expect.poll(async () => (await size(page))!.width).toBeLessThan(710);
  await actions.getByRole('button', { name: 'Dock beside' }).click();
  await expect(graph(page)).toBeVisible();
  await expect(finder(page)).toBeVisible();
  await actions.getByRole('button', { name: 'Stack tabs' }).click();
  await expect(finder(page)).toBeHidden();
  await expect.poll(async () => (await size(page))!.width).toBeGreaterThan(1200);
  await actions.getByRole('button', { name: 'Ingredient Finder' }).click();
  await expect(finder(page).getByRole('searchbox')).toHaveValue('Nirnroot');
  await expect.poll(() => size(page)).toBeUndefined();
  await actions.getByRole('button', { name: 'Ingredient Graph' }).click();
  await expect(graph(page)).toContainText('1 selected: Nirnroot');
  await expect.poll(async () => (await size(page))!.width).toBeGreaterThan(1200);
  await expect.poll(() => page.evaluate(() => {
    const raw = localStorage.getItem('alchemy.spike.layout');
    if (!raw) return false;
    const layout = JSON.parse(raw).layout;
    return layout.grid.root.data.some((group: { data: { views: string[]; activeView: string } }) =>
      group.data.views.length === 2 && group.data.activeView === 'graph') && !raw.includes('Nirnroot');
  })).toBe(true);
  await page.reload();
  await expect(graph(page)).toBeVisible();
  await expect(finder(page)).toBeHidden();
  await expect(graph(page)).toContainText('0 / 5,196 edges drawn');
  const graphTab = page.locator('.dv-tab').filter({ hasText: 'Ingredient Graph' });
  await graphTab.getByRole('button', { name: /close/i }).click();
  await expect.poll(() => size(page)).toBeUndefined();
  await actions.getByRole('button', { name: 'Ingredient Graph' }).click();
  await expect(graph(page)).toBeVisible();
  await actions.getByRole('button', { name: 'Reset layout' }).click();
  await expect(finder(page)).toBeVisible();
  await expect(graph(page)).toBeVisible();
});

test('drags a tab into another tool group and recovers a bad saved layout', async ({ page }) => {
  const graphTab = page.getByRole('tab', { name: 'Ingredient Graph' });
  const finderTab = page.getByRole('tab', { name: 'Ingredient Finder' });
  await graphTab.dragTo(finderTab, { sourcePosition: { x: 52, y: 12 }, targetPosition: { x: 85, y: 12 } });
  await expect(page.getByRole('tablist').filter({ has: graphTab }).getByRole('tab', { name: 'Ingredient Finder' })).toBeVisible();
  await workspace(page).getByRole('button', { name: 'Dock beside' }).click();
  await expect(finder(page)).toBeVisible();
  await expect(graph(page)).toBeVisible();
  await page.evaluate(() => localStorage.setItem('alchemy.spike.layout', '{invalid!'));
  await page.reload();
  await expect(finder(page)).toBeVisible();
  await expect(graph(page)).toBeVisible();
});

const nextPaint = (page: Page) => page.evaluate(() => new Promise<void>((resolve) =>
  requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));

test('measures feedback on the shipped full graph', async ({ page, browser }, info) => {
  const scope = graph(page).getByLabel('Edges', { exact: true });
  const filter = graph(page).getByRole('searchbox', { name: 'Edge effect query' });
  for (let i = 0; i < 6; i++) {
    await clickNode(page, i % 2 ? '00033674' : '0003365D');
    await expect.poll(() => drawn(page)).toBeGreaterThan(0);
    await nextPaint(page);
    await filter.fill('id:REFA');
    await expect.poll(() => drawn(page)).toBe(42);
    await nextPaint(page);
    await filter.fill('');
    await expect.poll(() => drawn(page)).toBeGreaterThan(42);
    await nextPaint(page);
    await scope.selectOption('all');
    await expect.poll(() => drawn(page)).toBe(5196);
    await nextPaint(page);
    await scope.selectOption('nearby');
    await expect.poll(() => drawn(page)).toBeLessThan(5196);
    await nextPaint(page);
  }
  const metrics = await page.evaluate(() => {
    const [open] = performance.getEntriesByName('graph/open');
    const [catalog] = performance.getEntriesByName('catalog/ready');
    const samples = (name: string) => performance.getEntriesByName(`graph/${name}`).map((e) => Math.round(e.duration));
    return {
      catalogReadyToGraphPaintMs: Math.round(open.startTime + open.duration - catalog.startTime),
      pickInNeighborhoodMs: samples('pick/nearby').slice(1), // Skip initial draw.
      filterNeighborhoodMs: samples('filter/nearby'),
      switchToWholeGraphMs: samples('switch/all'),
      switchBackToNeighborhoodMs: samples('switch/nearby'),
    };
  });
  expect(metrics.pickInNeighborhoodMs).toHaveLength(6);
  console.log(JSON.stringify(metrics));
  await info.attach('graph-timings.json', { body: JSON.stringify({ browser: browser.version(), ...metrics }, null, 2), contentType: 'application/json' });
});
