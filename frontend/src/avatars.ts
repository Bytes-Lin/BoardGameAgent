// 平台内置头像随前端离线分发，地址在开发代理和生产静态目录中一致。
export const avatarNames = {
  fox: '狐狸',
  cat: '小猫',
  bear: '小熊',
  rabbit: '兔子',
  owl: '猫头鹰',
  panda: '熊猫',
  corgi: '柯基',
  samoyed: '萨摩耶',
  penguin: '企鹅',
  seal: '海豹',
  frog: '青蛙',
  lion: '狮子',
  hedgehog: '刺猬',
  koala: '考拉',
  acorn: '橡果',
  mushroom: '蘑菇',
  astronaut: '宇航员',
  robot: '机器人',
} as const
export type AvatarId = keyof typeof avatarNames
export function avatarUrl(id: AvatarId = 'fox') {
  return '/assets/avatars/' + id + '.svg'
}

export function savedPreset(): AvatarId {
  const id = localStorage.getItem('boardgame.avatarPreset')
  return id && Object.hasOwn(avatarNames, id) ? (id as AvatarId) : 'fox'
}
