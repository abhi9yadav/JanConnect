import { Lang } from "./types";

export const DICTIONARY: Record<Lang, Record<string, string>> = {
  hi: {
    brand: "जनकनेक्ट",
    tagline: "स्वतंत्र स्थानीय विकास एवं नागरिक सूचना मंच",
    disclaimerShort:
      "जनकनेक्ट एक स्वतंत्र नागरिक मंच है। यह भारत सरकार, किसी राज्य सरकार या किसी जिला प्रशासन का आधिकारिक पोर्टल नहीं है।",
    tabFeed: "फ़ीड",
    tabExplore: "क्षेत्र",
    tabChaupal: "चौपाल",
    tabAskAI: "जन सहायक",
    tabProfile: "प्रोफ़ाइल",
    projects: "विकास कार्य",
    notices: "सूचनाएँ",
    tenders: "निविदाएँ",
    schemes: "योजनाएँ",
    demands: "जन माँग",
    reportIssue: "ज़मीनी रिपोर्ट",
    alerts: "सूचना अलर्ट",
    bookmarks: "सहेजे गए",
    search: "खोजें",
    selectArea: "मेरा क्षेत्र चुनें",
    langSwitch: "English",
    notAvailable: "जानकारी उपलब्ध नहीं है",
    officialRecord: "आधिकारिक स्रोत रिकॉर्ड",
    citizenContent: "नागरिक अवलोकन",
    sourceLabel: "मूल स्रोत देखें",
    followedAreas: "चुने गए क्षेत्र",
    noFollowedAreas: "अभी कोई क्षेत्र नहीं चुना गया है। कृपया अपना जिला, ब्लॉक या गाँव चुनें।",
    followArea: "क्षेत्र फ़ॉलो करें",
    following: "फ़ॉलो किया गया",
    unfollow: "हटाएँ",
    searchPlaceholder: "जिला, ब्लॉक, गाँव, परियोजना या सूचना खोजें...",
    sanctionedAmount: "स्वीकृत राशि",
    tenderValue: "निविदा अनुमानित मूल्य",
    awardedAmount: "अनुबंध राशि",
    releasedAmount: "अवमुक्त राशि",
    actualExpenditure: "वास्तविक व्यय",
    officialStatus: "दर्ज स्थिति",
    timelineTitle: "सार्वजनिक विकास खाता (टाइमलाइन)",
    schemeDisclaimer:
      "यह केवल सूचनात्मक विवरण है। जनकनेक्ट किसी भी योजना की पात्रता या स्वीकृति की गारंटी नहीं देता।",
    areaExpenditureDisclaimer:
      "अधूरे परियोजना वित्तीय अभिलेखों के आधार पर कुल क्षेत्रीय व्यय स्वतः नहीं जोड़ा जाता है।",
    signInRequired: "इस सुविधा के लिए साइन-इन आवश्यक है।",
    signIn: "साइन इन",
    register: "नया खाता",
    signOut: "साइन आउट",
    deleteAccount: "खाता हटाएँ",
    loading: "लोड हो रहा है...",
    retry: "पुनः प्रयास करें",
    save: "सहेजें",
    submit: "जमा करें",
    cancel: "रद्द करें",
    share: "साझा करें",
    apiServer: "API सर्वर URL",
    about: "हमारे बारे में",
  },
  en: {
    brand: "JanConnect",
    tagline: "Independent Hyperlocal Civic Information Platform",
    disclaimerShort:
      "JanConnect is an independent civic platform. It is NOT an official portal of the Government of India, any State Government, or any District Administration.",
    tabFeed: "Feed",
    tabExplore: "Explore",
    tabChaupal: "Chaupal",
    tabAskAI: "Ask AI",
    tabProfile: "Profile",
    projects: "Projects",
    notices: "Notices",
    tenders: "Tenders",
    schemes: "Schemes",
    demands: "Demands",
    reportIssue: "Field Report",
    alerts: "Alerts",
    bookmarks: "Bookmarks",
    search: "Search",
    selectArea: "Select Area",
    langSwitch: "हिन्दी",
    notAvailable: "Information not available",
    officialRecord: "Official Source Record",
    citizenContent: "Citizen Observation",
    sourceLabel: "View Original Source",
    followedAreas: "Followed Areas",
    noFollowedAreas: "No areas followed yet. Select your district, block, or village to personalize your feed.",
    followArea: "Follow Area",
    following: "Following",
    unfollow: "Remove",
    searchPlaceholder: "Search district, block, village, project, or notice...",
    sanctionedAmount: "Sanctioned Amount",
    tenderValue: "Estimated Tender Value",
    awardedAmount: "Awarded Contract Amount",
    releasedAmount: "Released Amount",
    actualExpenditure: "Actual Expenditure",
    officialStatus: "Recorded Official Status",
    timelineTitle: "Public Development Ledger (Timeline)",
    schemeDisclaimer:
      "Informational summary only. JanConnect does not guarantee eligibility or scheme approval.",
    areaExpenditureDisclaimer:
      "Aggregate area expenditure is not computed automatically when project financial records are incomplete.",
    signInRequired: "Please sign in to use this feature.",
    signIn: "Sign In",
    register: "Register",
    signOut: "Sign Out",
    deleteAccount: "Delete Account",
    loading: "Loading...",
    retry: "Retry",
    save: "Save",
    submit: "Submit",
    cancel: "Cancel",
    share: "Share",
    apiServer: "API Server URL",
    about: "About & Privacy",
  },
};

export function formatINR(amount: string | null | undefined, lang: Lang): string {
  if (amount === null || amount === undefined || amount === "") {
    return DICTIONARY[lang].notAvailable;
  }
  const num = Number(amount);
  if (Number.isNaN(num)) return DICTIONARY[lang].notAvailable;
  try {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: "INR",
      maximumFractionDigits: 2,
    }).format(num);
  } catch {
    return `₹${num.toFixed(2)}`;
  }
}

export function formatDateShort(iso: string | null | undefined, lang: Lang): string {
  if (!iso) return DICTIONARY[lang].notAvailable;
  return iso.slice(0, 10);
}
