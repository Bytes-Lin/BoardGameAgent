// 多客户端验收用例。仅在手动启动前后端并明确执行 Playwright 时运行。
import { expect, test } from '@playwright/test'

test('六个独立身份进入同一桌，开局并恢复本人的座位', async ({ browser }) => {
  const contexts = await Promise.all(
    Array.from({ length: 6 }, () => browser.newContext()),
  )
  try {
    const pages = await Promise.all(
      contexts.map((context) => context.newPage()),
    )
    for (const [i, page] of pages.entries()) {
      await page.goto('http://localhost:5173')
      if (!i) {
        await page.getByRole('button', { name: '创建房间' }).click()
        const form = page.getByRole('dialog', { name: '创建房间' })
        await form.getByLabel('玩家昵称').fill('玩家1')
        await form.getByLabel('游戏版型').selectOption('ww_6')
        await form.getByRole('button', { name: '创建房间' }).click()
      } else {
        await page
          .locator('article')
          .filter({ hasText: '玩家1的房间' })
          .getByRole('button', { name: '加入' })
          .click()
        const form = page.getByRole('dialog', { name: '加入房间' })
        await form.getByLabel('玩家昵称').fill('玩家' + (i + 1))
        await form.getByRole('button', { name: '加入房间' }).click()
        await page.getByRole('button', { name: '准备', exact: true }).click()
      }
      await expect(
        page.getByRole('heading', { name: '玩家1的房间' }),
      ).toBeVisible()
    }
    const host = pages[0]!
    await host.getByRole('button', { name: '开始对局' }).click()
    for (const page of pages) {
      // 私密行动可能已自动弹出，收起后从公共页头查看本人的身份。
      const identity = page
        .locator('.room-tools button')
        .filter({ hasText: '我的身份' })
      await expect(identity).toBeAttached()
      while (await page.locator('dialog[open]').count())
        await page.keyboard.press('Escape')
      await identity.click()
      await expect(page.getByRole('dialog', { name: '我的身份' })).toBeVisible()
      await page.keyboard.press('Escape')
    }
    const dialogs = host.locator('dialog[open]')
    while (await dialogs.count()) await host.keyboard.press('Escape')
    await host.getByRole('button', { name: '暂停游戏' }).click()
    const player = pages[1]!
    await player.reload()
    await expect(player.getByText('游戏已暂停', { exact: true })).toBeVisible()
    await host.getByRole('button', { name: '继续游戏' }).click()
    await expect(player.getByText('游戏已暂停', { exact: true })).toHaveCount(0)
  } finally {
    await Promise.all(contexts.map((context) => context.close()))
  }
})
