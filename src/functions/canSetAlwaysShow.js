function canSetAlwaysShow(item) {
  const creatorLogin = currentEvent?.creatorLogin;
  const isEventCreator = currentUserIsLocal
    ? String(currentEvent?.creatorId || '') === currentUserId
      && typeof creatorLogin === 'string'
      && creatorLogin.trim().toLocaleLowerCase() === currentUserKey()
    : isCurrentEventCreator();
  if (isEventCreator) return true;

  if (item.itemCreatorId !== currentUserId || item.itemCreatorProvider !== currentUserProvider) {
    return false;
  }
  return !currentUserIsLocal
    || (typeof item.itemCreatorLogin === 'string'
      && item.itemCreatorLogin.trim().toLocaleLowerCase() === currentUserKey());
}
