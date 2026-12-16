{
  const REGION_OF_THE_ACCOUNT = "itua";
  const REGION_OF_THE_CONNECTION = "geo";
  const REGION_SERVED_AT_THE_ROOT = "us";
  const LANGUAGE_SERVED_AT_THE_ROOT = "en";
  const ALREADY_SENT_HOME = "kasualPadSentToTheHomePage";

  const cookie = (name) =>
    document.cookie.split("; ").find((entry) => entry.startsWith(`${name}=`))?.slice(name.length + 1);

  const region = () =>
    (cookie(REGION_OF_THE_ACCOUNT) || cookie(REGION_OF_THE_CONNECTION) || REGION_SERVED_AT_THE_ROOT).toLowerCase();

  const isTheRootInTheRightLanguage = () =>
    region() === REGION_SERVED_AT_THE_ROOT && navigator.language.startsWith(LANGUAGE_SERVED_AT_THE_ROOT);

  const isAtTheRoot = window === top && location.pathname === "/";

  if (isAtTheRoot && !isTheRootInTheRightLanguage() && !sessionStorage.getItem(ALREADY_SENT_HOME)) {
    sessionStorage.setItem(ALREADY_SENT_HOME, "true");
    location.replace(`/${region()}?l=${navigator.language}`);
  }
}
