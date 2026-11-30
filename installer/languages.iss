; Tworzy tools/gen_installer_langs.py z spinacz/languages.py – nie zmieniać ręcznie.

; pierwszy = domyślny, gdy języka systemu nie ma na liście (jak w programie: angielski)
[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl,languages\en.isl"
Name: "sr"; MessagesFile: "compiler:Default.isl,languages\sr.isl"
Name: "sr_latn"; MessagesFile: "compiler:Default.isl,languages\sr_latn.isl"
Name: "hr"; MessagesFile: "compiler:Default.isl,languages\hr.isl"
Name: "bs"; MessagesFile: "compiler:Default.isl,languages\bs.isl"
Name: "nb"; MessagesFile: "compiler:Languages\Norwegian.isl,languages\nb.isl"
Name: "nn"; MessagesFile: "compiler:Default.isl,languages\nn.isl"
Name: "hsb"; MessagesFile: "compiler:Default.isl,languages\hsb.isl"
Name: "dsb"; MessagesFile: "compiler:Default.isl,languages\dsb.isl"
Name: "ast"; MessagesFile: "compiler:Default.isl,languages\ast.isl"
Name: "br"; MessagesFile: "compiler:Default.isl,languages\br.isl"
Name: "ca"; MessagesFile: "compiler:Languages\Catalan.isl,languages\ca.isl"
Name: "cs"; MessagesFile: "compiler:Languages\Czech.isl,languages\cs.isl"
Name: "co"; MessagesFile: "compiler:Languages\Corsican.isl,languages\co.isl"
Name: "cy"; MessagesFile: "compiler:Default.isl,languages\cy.isl"
Name: "da"; MessagesFile: "compiler:Languages\Danish.isl,languages\da.isl"
Name: "se"; MessagesFile: "compiler:Default.isl,languages\se.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl,languages\de.isl"
Name: "et"; MessagesFile: "compiler:Default.isl,languages\et.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl,languages\es.isl"
Name: "eu"; MessagesFile: "compiler:Default.isl,languages\eu.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl,languages\fr.isl"
Name: "fy"; MessagesFile: "compiler:Default.isl,languages\fy.isl"
Name: "fur"; MessagesFile: "compiler:Default.isl,languages\fur.isl"
Name: "fo"; MessagesFile: "compiler:Default.isl,languages\fo.isl"
Name: "ga"; MessagesFile: "compiler:Default.isl,languages\ga.isl"
Name: "gv"; MessagesFile: "compiler:Default.isl,languages\gv.isl"
Name: "gd"; MessagesFile: "compiler:Default.isl,languages\gd.isl"
Name: "gl"; MessagesFile: "compiler:Default.isl,languages\gl.isl"
Name: "is"; MessagesFile: "compiler:Default.isl,languages\is.isl"
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl,languages\it.isl"
Name: "csb"; MessagesFile: "compiler:Default.isl,languages\csb.isl"
Name: "kw"; MessagesFile: "compiler:Default.isl,languages\kw.isl"
Name: "lv"; MessagesFile: "compiler:Default.isl,languages\lv.isl"
Name: "lb"; MessagesFile: "compiler:Default.isl,languages\lb.isl"
Name: "lt"; MessagesFile: "compiler:Default.isl,languages\lt.isl"
Name: "hu"; MessagesFile: "compiler:Languages\Hungarian.isl,languages\hu.isl"
Name: "mt"; MessagesFile: "compiler:Default.isl,languages\mt.isl"
Name: "nl"; MessagesFile: "compiler:Languages\Dutch.isl,languages\nl.isl"
Name: "oc"; MessagesFile: "compiler:Default.isl,languages\oc.isl"
Name: "nds"; MessagesFile: "compiler:Default.isl,languages\nds.isl"
Name: "pl"; MessagesFile: "compiler:Languages\Polish.isl,languages\pl.isl"
Name: "pt"; MessagesFile: "compiler:Languages\Portuguese.isl,languages\pt.isl"
Name: "ro"; MessagesFile: "compiler:Default.isl,languages\ro.isl"
Name: "rm"; MessagesFile: "compiler:Default.isl,languages\rm.isl"
Name: "sc"; MessagesFile: "compiler:Default.isl,languages\sc.isl"
Name: "sq"; MessagesFile: "compiler:Default.isl,languages\sq.isl"
Name: "szl"; MessagesFile: "compiler:Default.isl,languages\szl.isl"
Name: "sk"; MessagesFile: "compiler:Languages\Slovak.isl,languages\sk.isl"
Name: "sl"; MessagesFile: "compiler:Languages\Slovenian.isl,languages\sl.isl"
Name: "fi"; MessagesFile: "compiler:Languages\Finnish.isl,languages\fi.isl"
Name: "sv"; MessagesFile: "compiler:Languages\Swedish.isl,languages\sv.isl"
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl,languages\tr.isl"
Name: "el"; MessagesFile: "compiler:Default.isl,languages\el.isl"
Name: "ba"; MessagesFile: "compiler:Default.isl,languages\ba.isl"
Name: "be"; MessagesFile: "compiler:Default.isl,languages\be.isl"
Name: "bg"; MessagesFile: "compiler:Languages\Bulgarian.isl,languages\bg.isl"
Name: "mk"; MessagesFile: "compiler:Default.isl,languages\mk.isl"
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl,languages\ru.isl"
Name: "tt"; MessagesFile: "compiler:Default.isl,languages\tt.isl"
Name: "uk"; MessagesFile: "compiler:Languages\Ukrainian.isl,languages\uk.isl"
Name: "cv"; MessagesFile: "compiler:Default.isl,languages\cv.isl"

[Code]
{ Język kreatora dla języka interfejsu Windows – tak samo dobiera go Inno Setup (uilanguage): najpierw ten
  sam identyfikator, potem pierwszy z tym samym językiem podstawowym, na końcu angielski. }
function LanguageOfWindows(const LangID: Integer): String;
begin
  Result := '';
  case LangID of
    $0409: Result := 'en';
    $281A: Result := 'sr';
    $241A: Result := 'sr_latn';
    $041A: Result := 'hr';
    $141A: Result := 'bs';
    $0414: Result := 'nb';
    $0814: Result := 'nn';
    $042E: Result := 'hsb';
    $082E: Result := 'dsb';
    $047E: Result := 'br';
    $0403: Result := 'ca';
    $0405: Result := 'cs';
    $0483: Result := 'co';
    $0452: Result := 'cy';
    $0406: Result := 'da';
    $043B: Result := 'se';
    $0407: Result := 'de';
    $0425: Result := 'et';
    $0C0A: Result := 'es';
    $042D: Result := 'eu';
    $040C: Result := 'fr';
    $0462: Result := 'fy';
    $0438: Result := 'fo';
    $083C: Result := 'ga';
    $0491: Result := 'gd';
    $0456: Result := 'gl';
    $040F: Result := 'is';
    $0410: Result := 'it';
    $0426: Result := 'lv';
    $046E: Result := 'lb';
    $0427: Result := 'lt';
    $040E: Result := 'hu';
    $043A: Result := 'mt';
    $0413: Result := 'nl';
    $0482: Result := 'oc';
    $0415: Result := 'pl';
    $0816: Result := 'pt';
    $0418: Result := 'ro';
    $0417: Result := 'rm';
    $041C: Result := 'sq';
    $041B: Result := 'sk';
    $0424: Result := 'sl';
    $040B: Result := 'fi';
    $041D: Result := 'sv';
    $041F: Result := 'tr';
    $0408: Result := 'el';
    $046D: Result := 'ba';
    $0423: Result := 'be';
    $0402: Result := 'bg';
    $042F: Result := 'mk';
    $0419: Result := 'ru';
    $0444: Result := 'tt';
    $0422: Result := 'uk';
  end;
  if Result = '' then
    case LangID and $3FF of
      $09: Result := 'en';
      $1A: Result := 'sr';
      $14: Result := 'nb';
      $2E: Result := 'hsb';
      $7E: Result := 'br';
      $03: Result := 'ca';
      $05: Result := 'cs';
      $83: Result := 'co';
      $52: Result := 'cy';
      $06: Result := 'da';
      $3B: Result := 'se';
      $07: Result := 'de';
      $25: Result := 'et';
      $0A: Result := 'es';
      $2D: Result := 'eu';
      $0C: Result := 'fr';
      $62: Result := 'fy';
      $38: Result := 'fo';
      $3C: Result := 'ga';
      $91: Result := 'gd';
      $56: Result := 'gl';
      $0F: Result := 'is';
      $10: Result := 'it';
      $26: Result := 'lv';
      $6E: Result := 'lb';
      $27: Result := 'lt';
      $0E: Result := 'hu';
      $3A: Result := 'mt';
      $13: Result := 'nl';
      $82: Result := 'oc';
      $15: Result := 'pl';
      $16: Result := 'pt';
      $18: Result := 'ro';
      $17: Result := 'rm';
      $1C: Result := 'sq';
      $1B: Result := 'sk';
      $24: Result := 'sl';
      $0B: Result := 'fi';
      $1D: Result := 'sv';
      $1F: Result := 'tr';
      $08: Result := 'el';
      $6D: Result := 'ba';
      $23: Result := 'be';
      $02: Result := 'bg';
      $2F: Result := 'mk';
      $19: Result := 'ru';
      $44: Result := 'tt';
      $22: Result := 'uk';
    else
      Result := 'en';
    end;
end;
