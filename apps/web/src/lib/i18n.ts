export type Lang = "hi" | "en";

export const DICTIONARY: Record<Lang, Record<string, string>> = {
  hi: {
    brand: "जनकनेक्ट",
    tagline: "स्वतंत्र स्थानीय विकास एवं नागरिक सूचना मंच",
    disclaimerShort:
      "जनकनेक्ट एक स्वतंत्र नागरिक मंच है। यह भारत सरकार, उत्तर प्रदेश सरकार या किसी जिला प्रशासन का आधिकारिक पोर्टल नहीं है।",
    navHome: "होम",
    navFeed: "फ़ीड",
    navProjects: "विकास कार्य",
    navNotices: "सूचनाएँ",
    navTenders: "निविदाएँ",
    navSchemes: "योजनाएँ",
    navExplore: "क्षेत्र खोजें",
    navMap: "मानचित्र",
    navSearch: "खोजें",
    navChaupal: "चौपाल",
    navDemands: "जन माँग",
    navReport: "रिपोर्ट",
    navAskAI: "जन सहायक AI",
    navNotifications: "सूचना अलर्ट",
    navProfile: "प्रोफ़ाइल",
    navOnboarding: "मेरा क्षेत्र चुनें",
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
    searchPlaceholder: "जिला, ब्लॉक, गाँव, परियोजना या सूचना खोजें (जैसे Allahabad / प्रयागराज)...",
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
    about: "हमारे बारे में",
    privacy: "गोपनीयता नीति",
    terms: "सेवा की शर्तें",
  },
  en: {
    brand: "JanConnect",
    tagline: "Independent Hyperlocal Civic Information Platform",
    disclaimerShort:
      "JanConnect is an independent civic platform. It is NOT an official portal of the Government of India, Uttar Pradesh, or any District Administration.",
    navHome: "Home",
    navFeed: "Feed",
    navProjects: "Projects",
    navNotices: "Notices",
    navTenders: "Tenders",
    navSchemes: "Schemes",
    navExplore: "Explore",
    navMap: "Map",
    navSearch: "Search",
    navChaupal: "Chaupal",
    navDemands: "Demands",
    navReport: "Report",
    navAskAI: "Ask AI",
    navNotifications: "Alerts",
    navProfile: "Profile",
    navOnboarding: "Select Area",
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
    searchPlaceholder: "Search district, block, village, project, or notice (e.g., Allahabad / प्रयागराज)...",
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
    about: "About",
    privacy: "Privacy",
    terms: "Terms",
  },
};

export function formatINR(amount: string | null | undefined, lang: Lang): string {
  if (amount === null || amount === undefined || amount === "") {
    return DICTIONARY[lang].notAvailable;
  }
  const num = Number(amount);
  if (Number.isNaN(num)) return DICTIONARY[lang].notAvailable;
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(num);
}
