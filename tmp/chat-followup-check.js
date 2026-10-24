async (page) => {
  await page.getByRole('textbox', { name: 'Chat message' }).fill('Which other movies did that director direct?');
  await page.getByRole('button', { name: 'Send message', exact: true }).click();
  await page.getByRole('button', { name: 'Send message', exact: true }).waitFor({ state: 'visible', timeout: 60000 });
}
