import Constants from "expo-constants";
import {Platform} from "react-native";
import {apiPut} from "./api";
import {setSecureItem,getSecureItem,removeSecureItem} from "./storage";

const key="jc_push_device";
export async function disconnectPush(auth:string){
  const token=await getSecureItem(key);
  if(token && auth){
    await apiPut("/notifications/device",{token,enabled:false},auth);
    await removeSecureItem(key);
  }
}

export async function connectPush(auth:string,hi:boolean){
  const projectId=Constants.easConfig?.projectId||Constants.expoConfig?.extra?.eas?.projectId;
  const unavailable=hi?"पुश के लिए कॉन्फ़िगर किया हुआ डेवलपमेंट बिल्ड चाहिए।":"Remote push needs a configured development build.";
  if(Constants.appOwnership==="expo"||!projectId||Platform.OS==="web")throw new Error(unavailable);
  const native=require("expo-notifications");
  if(!native.getExpoPushTokenAsync)throw new Error(unavailable);
  if(Platform.OS==="android")await native.setNotificationChannelAsync("civic",{name:"JanConnect",importance:native.AndroidImportance.DEFAULT});
  const permission=await native.requestPermissionsAsync();
  if(!permission.granted)throw new Error(hi?"सूचना की अनुमति आवश्यक है":"Notification permission is required");
  const {data:token}=await native.getExpoPushTokenAsync({projectId});
  const previous=await getSecureItem(key);
  if(previous&&previous!==token)await disconnectPush(auth);
  await apiPut("/notifications/device",{token,enabled:true},auth);
  await setSecureItem(key,token);
}
