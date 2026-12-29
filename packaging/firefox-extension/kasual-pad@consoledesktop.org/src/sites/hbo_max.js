{
  KasualPad.HboMaxSite = class extends KasualPad.WebSite {
    marksTheFocus() {
      return false;
    }
  };

  KasualPad.navigateWithThePad((addressToast) => new KasualPad.HboMaxSite(addressToast));
}
