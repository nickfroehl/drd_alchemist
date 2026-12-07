import { expect, test } from '@playwright/test';

for (const testCase of [
  { port: 4274, lens: 'Discovered only', anonymous: false },
  { port: 4275, lens: 'Discovered + anonymous', anonymous: true },
]) {
  test(`renders the ${testCase.lens} Python view without raw catalog requests`, async ({ page }, info) => {
    const origin = `http://127.0.0.1:${testCase.port}`;
    const requests: string[] = [];
    page.on('request', (request) => { requests.push(request.url()); });
    await page.goto(origin);
    const finder = page.getByRole('region', { name: 'Ingredient tool' });
    const graph = page.getByRole('region', { name: 'Graph tool' });
    await expect(page.getByText(testCase.lens, { exact: true })).toBeVisible();
    await expect(graph).toContainText(testCase.anonymous ? '3 ingredients' : '2 ingredients');
    const apple = finder.locator('.ingredients').getByRole('button', { name: /Fixture Apple/ });
    await apple.click();
    const appleIcon = apple.locator('img');
    await expect.poll(() => appleIcon.evaluate((img) => (img as HTMLImageElement).naturalWidth)).toBe(12);
    const appleUrl = (await appleIcon.getAttribute('src'))!;
    await expect.poll(() => page.evaluate(() => window.graphProbe?.artwork('00000001'))).toContain(appleUrl);
    const details = finder.getByRole('region', { name: 'Selected ingredient details' });
    const named = details.getByRole('listitem').filter({ hasText: 'Restore Fatigue' });
    const effectIcon = named.locator('img');
    await expect.poll(() => effectIcon.evaluate((img) => (img as HTMLImageElement).naturalWidth)).toBe(12);
    const effectIconUrl = await effectIcon.getAttribute('src');
    await expect(details.getByText('Fixture secret harmful effect')).toHaveCount(0);
    const effect = graph.getByRole('searchbox', { name: 'Edge effect query' });
    const edgeCard = graph.getByRole('region', { name: 'Graph edge effect' });
    if (testCase.anonymous) {
      const unknown = details.getByRole('listitem').filter({ hasText: '(Unknown Effect)' });
      await expect(unknown).toBeVisible();
      await expect(unknown.locator('img')).toHaveCount(0);
      await expect(finder.getByRole('button', { name: /Fixture Barley/ })).toBeVisible();
      await effect.fill('@unknown');
      await expect(graph).toContainText('2 / 4 edges drawn');
      const at = await page.evaluate(() => window.graphProbe!.edgePoint(null));
      await page.mouse.move(at!.x, at!.y);
      await expect(edgeCard).toContainText('(Unknown Effect)');
      await expect(edgeCard.locator('img')).toHaveCount(0);
      await page.screenshot({ path: info.outputPath('anonymous-edges.png') });
      const legend = graph.getByRole('complementary', { name: 'Edge color legend' });
      await legend.getByRole('button', { name: 'Legend' }).click();
      await expect(legend.getByRole('listitem')).toHaveText(['Unknown effects']);
      await expect(legend.locator('.graph-legend-line')).toHaveCSS('border-top-style', 'dashed');
      await legend.getByRole('button', { name: 'Legend' }).click();
      await graph.getByRole('button', { name: 'Keep selection + neighbors' }).click();
      await expect.poll(() => page.evaluate(() => window.graphProbe!.visibleNodes())).toEqual(['00000001', '00000002']);
      await graph.getByRole('button', { name: 'Clear node scope' }).click();
      await effect.fill('id:REFA');
      await expect(graph).toContainText('1 / 4 edges drawn');
    } else {
      await expect(details.getByText('(Unknown Effect)', { exact: true })).toHaveCount(0);
      await expect(finder.getByRole('button', { name: /Fixture Barley/ })).toHaveCount(0);
      await expect(graph).toContainText('1 / 1 edges drawn');
    }
    const at = await page.evaluate(() => window.graphProbe!.edgePoint('REFA'));
    await page.mouse.move(at!.x, at!.y);
    await expect(edgeCard).toContainText('Restore Fatigue');
    await expect(edgeCard.locator('img')).toHaveAttribute('src', effectIconUrl!);

    await finder.getByRole('tab', { name: 'Ingredients by effect' }).click();
    const filter = finder.getByRole('tabpanel', { name: 'Ingredients by effect' });
    const search = filter.getByRole('searchbox', { name: 'Find effect names' });
    await search.fill('harmful');
    await expect(filter).toContainText('No disclosed effect names match.');
    await search.fill('restore fatigue');
    await filter.getByRole('checkbox', { name: 'Restore Fatigue', exact: true }).check();
    await expect(filter).toContainText('2 matching ingredients');
    await expect(filter.getByRole('button', { name: /Fixture Barley/ })).toHaveCount(0);
    await filter.getByRole('checkbox', { name: 'Show only matches in graph' }).check();
    const nodes = () => page.evaluate(() => window.graphProbe!.visibleNodes());
    await expect.poll(nodes).toEqual(['00000001', '00000003']);
    await finder.getByRole('tab', { name: 'Ingredient name search' }).click();
    await expect.poll(nodes).toEqual(['00000001', '00000003']);
    const checklist = graph.getByRole('region', { name: 'Filter Nodes' });
    await checklist.getByRole('button', { name: /^Filter Nodes/ }).click();
    await expect(checklist.getByRole('checkbox')).toHaveCount(testCase.anonymous ? 3 : 2);
    await checklist.getByRole('checkbox', { name: /Fixture Apple/ }).uncheck();
    await expect.poll(nodes).toEqual(['00000003']);
    await finder.getByRole('tab', { name: 'Ingredients by effect' }).click();
    await expect(filter.getByRole('checkbox', { name: /Show only matches in graph/ })).not.toBeChecked();
    await filter.getByRole('button', { name: 'Add results to graph nodes' }).click();
    await expect.poll(nodes).toEqual(['00000001', '00000003']);
    const catalogRequests = requests.map((url) => new URL(url).pathname)
      .filter((path) => path.startsWith('/api/v1/') && !path.startsWith('/api/v1/icons/'));
    expect([...new Set(catalogRequests)].sort()).toEqual([
      '/api/v1/context', '/api/v1/effects', ...(testCase.anonymous ? ['/api/v1/filter/edges'] : []),
      '/api/v1/filter/ingredients', '/api/v1/graph', '/api/v1/ingredients', '/api/v1/search/effects',
    ]);
    expect(requests).toContain(`${origin}${appleUrl}`);
    expect(requests.every((url) => url.startsWith(`${origin}/`) && !url.includes('spike-catalog.json'))).toBe(true);
  });
}
