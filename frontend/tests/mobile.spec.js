const {test,expect}=require('@playwright/test');
for (const width of [375,390,1366]) {
 test('responsive isolated public demo '+width,async({page})=>{
  await page.setViewportSize({width,height:844});await page.emulateMedia({colorScheme:'light'});
  await page.goto('/');
  await expect(page.getByRole('heading',{name:'Workspace sign in'})).toBeVisible();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
  await page.getByRole('button',{name:'Switch to dark theme'}).click();
  await expect(page.locator('.theme-root')).toHaveClass(/dark/);
  await page.reload();await expect(page.locator('.theme-root')).toHaveClass(/dark/);
  await page.getByRole('button',{name:/Try public demo/}).click();
  await expect(page.getByText('Fictional sample knowledge')).toBeVisible();
  await expect(page.getByRole('button',{name:'Upload document'})).toHaveCount(0);
  await page.getByRole('button',{name:'What is the warranty period?'}).click();
  await page.getByRole('button',{name:'Send question'}).click();
  await expect(page.getByText(/12 months/).first()).toBeVisible();
  await expect(page.getByText('demo-keyword',{exact:true})).toBeVisible();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
  await page.getByRole('button',{name:'Exit demo'}).click();
  await expect(page.getByRole('heading',{name:'Workspace sign in'})).toBeVisible();
 });
}
