import { createPublicClient, createWalletClient, custom, http, encodeFunctionData } from "https://esm.sh/viem@2.58.13";
import { bscTestnet as viemBsc } from "https://esm.sh/viem@2.58.13/chains";
import { ZamaSDK } from "https://esm.sh/@zama-fhe/sdk@3.9.2?external=viem";
import { web } from "https://esm.sh/@zama-fhe/sdk@3.9.2/web?external=viem";
import { createConfig } from "https://esm.sh/@zama-fhe/sdk@3.9.2/viem?external=viem";
import { bscTestnet as fheBsc } from "https://esm.sh/@zama-fhe/sdk@3.9.2/chains?external=viem";

const EMPLOYER = "0x41cad240569f30fc4eb98568fb64a9a72f01e140";
const VEILPAY = "0x2d78729d1a2f65927dd535f67d09d71d0fcedcb5";
const RUN = 1n;
// Karyawan demo = akun MetaMask lain milik Gabe sendiri (jujur: bukan orang lain).
// Gaji demo 2/3/4 cUSDCMock, total 9 dari 10 yang sudah di-wrap.
const EMPLOYEES = [
  { label: "Karyawan 1 (akun MetaMask baru Gabe)", addr: "0x2a9f46fa33b4185a276e5c90589f45a00d6db122", salary: 2000000n },
  { label: "Karyawan 2 (akun impor Gabe)", addr: "0xb9d108eb321ec21510d2a275e522c31ee71bfa70", salary: 3000000n },
  { label: "Karyawan 3 (wallet employer sendiri)", addr: EMPLOYER, salary: 4000000n },
];
const ABI = [
  { type: "function", name: "submitSalary", stateMutability: "nonpayable", inputs: [{name:"runId",type:"uint256"},{name:"employee",type:"address"},{name:"encryptedSalary",type:"bytes32"},{name:"inputProof",type:"bytes"}], outputs: [] },
  { type: "function", name: "finalizeRun", stateMutability: "nonpayable", inputs: [{name:"runId",type:"uint256"}], outputs: [] },
  { type: "function", name: "claimSalary", stateMutability: "nonpayable", inputs: [{name:"runId",type:"uint256"}], outputs: [{name:"transferred",type:"bytes32"}] },
  { type: "function", name: "runInfo", stateMutability: "view", inputs: [{name:"runId",type:"uint256"}], outputs: [{name:"employeeCount",type:"uint32"},{name:"finalized",type:"bool"},{name:"exists",type:"bool"}] },
  { type: "function", name: "hasSalary", stateMutability: "view", inputs: [{name:"runId",type:"uint256"},{name:"employee",type:"address"}], outputs: [{name:"",type:"bool"}] },
  { type: "function", name: "hasClaimed", stateMutability: "view", inputs: [{name:"runId",type:"uint256"},{name:"employee",type:"address"}], outputs: [{name:"",type:"bool"}] },
];
const logEl = document.getElementById("log");
const btn = {};
["connect","gas1","gas2","sub1","sub2","sub3","finalize","claim"].forEach(id => btn[id] = document.getElementById(id));
let account = null, sdk = null;
const log = m => { logEl.textContent += "\n" + m; };
const rpc = (method, params) => window.ethereum.request({ method, params });

async function waitReceipt(hash) {
  for (let i = 0; i < 90; i++) {
    const r = await rpc("eth_getTransactionReceipt", [hash]);
    if (r) {
      if (r.status === "0x1") { log("✅ Sukses di block " + parseInt(r.blockNumber,16) + " · gasUsed " + parseInt(r.gasUsed,16)); return r; }
      throw new Error("Transaksi revert: " + hash);
    }
    await new Promise(res => setTimeout(res, 2000));
  }
  throw new Error("Receipt belum muncul 3 menit — jangan kirim ulang, kirim tx ke Hanif: " + hash);
}
async function sendTx(label, tx) {
  log("Mengirim " + label + "… setujui di MetaMask.");
  const hash = await rpc("eth_sendTransaction", [tx]);
  log(label + " tx: " + hash);
  log("Explorer: https://testnet.bscscan.com/tx/" + hash);
  await waitReceipt(hash);
  return hash;
}
async function readRun() {
  const pub = createPublicClient({ chain: viemBsc, transport: http("https://bsc-testnet-rpc.publicnode.com") });
  const info = await pub.readContract({ address: VEILPAY, abi: ABI, functionName: "runInfo", args: [RUN] });
  log("State run 1: employeeCount=" + info[0] + " finalized=" + info[1] + " exists=" + info[2]);
  for (const e of EMPLOYEES) {
    const has = await pub.readContract({ address: VEILPAY, abi: ABI, functionName: "hasSalary", args: [RUN, e.addr] });
    const claimed = await pub.readContract({ address: VEILPAY, abi: ABI, functionName: "hasClaimed", args: [RUN, e.addr] });
    log(e.label + ": hasSalary=" + has + " hasClaimed=" + claimed);
  }
  return info;
}

btn.connect.onclick = async () => {
  try {
    if (!window.ethereum) throw new Error("MetaMask tidak terdeteksi di browser ini.");
    const accounts = await rpc("eth_requestAccounts", []);
    account = (accounts[0] || "").toLowerCase();
    try { await rpc("wallet_switchEthereumChain", [{ chainId: "0x61" }]); }
    catch (e) {
      if (e && e.code === 4902) await rpc("wallet_addEthereumChain", [{ chainId:"0x61", chainName:"BNB Smart Chain Testnet", nativeCurrency:{name:"tBNB",symbol:"tBNB",decimals:18}, rpcUrls:["https://data-seed-prebsc-1-s1.binance.org:8545"], blockExplorerUrls:["https://testnet.bscscan.com"] }]);
      else throw e;
    }
    const chain = await rpc("eth_chainId", []);
    if (chain !== "0x61") throw new Error("Jaringan bukan BSC Testnet (97). Berhenti.");
    const bal = await rpc("eth_getBalance", [account, "latest"]);
    logEl.textContent = "Terhubung: " + account + "\nSaldo: " + (Number(BigInt(bal))/1e18) + " tBNB\nJaringan: BSC Testnet (97)";
    const isEmployer = account === EMPLOYER;
    const isEmployee = EMPLOYEES.some(e => e.addr === account);
    log(isEmployer ? "Peran: employer — tombol gas/submit/finalize aktif." : isEmployee ? "Peran: karyawan — tombol klaim aktif (run harus sudah finalize)." : "Alamat ini bukan employer/karyawan demo. Berhenti.");
    if (isEmployer) {
      const publicClient = createPublicClient({ chain: viemBsc, transport: http("https://bsc-testnet-rpc.publicnode.com") });
      const walletClient = createWalletClient({ chain: viemBsc, transport: custom(window.ethereum) });
      const config = createConfig({ chains: [fheBsc], publicClient, walletClient, relayers: { [fheBsc.id]: web({ offloadEncrypt: false }) } });
      sdk = new ZamaSDK(config);
      ["gas1","gas2","sub1","sub2","sub3"].forEach(id => btn[id].disabled = false);
    }
    if (isEmployee) btn.claim.disabled = false;
    await readRun();
  } catch (e) { logEl.textContent = "Gagal: " + (e && e.message ? e.message : e); }
};

async function fundGas(idx) {
  const e = EMPLOYEES[idx];
  try {
    btn["gas"+(idx+1)].disabled = true;
    await sendTx("gas-karyawan"+(idx+1), { from: account, to: e.addr, value: "0x" + (5000000000000000n).toString(16) }); // 0.005 tBNB
  } catch (err) { log("Gagal gas: " + (err.message || err) + "\nBerhenti, kirim log ke Hanif."); }
}
btn.gas1.onclick = () => fundGas(0);
btn.gas2.onclick = () => fundGas(1);

async function submit(idx) {
  const e = EMPLOYEES[idx];
  const id = "sub" + (idx + 1);
  try {
    btn[id].disabled = true;
    log("Mengenkripsi gaji " + e.label + " via Zama SDK (relayer testnet)… bisa 30-120 detik, jangan tutup halaman.");
    const { encryptedValues, inputProof } = await sdk.encrypt({
      values: [{ value: e.salary, type: "euint64" }],
      contractAddress: VEILPAY,
      userAddress: account,
    });
    log("Enkripsi selesai. Handle: " + encryptedValues[0]);
    const data = encodeFunctionData({ abi: ABI, functionName: "submitSalary", args: [RUN, e.addr, encryptedValues[0], inputProof] });
    await sendTx("submitSalary-karyawan"+(idx+1), { from: account, to: VEILPAY, data });
    await readRun();
    if (idx === 2) { btn.finalize.disabled = false; log("Ketiga gaji masuk. Lanjut Finalize."); }
  } catch (err) {
    log("Gagal submit karyawan " + (idx+1) + ": " + (err.message || err));
    log("Berhenti di sini, kirim log ke Hanif. Jangan klik ulang sebelum dicek (hasSalary dicek dari state).");
    try { await readRun(); } catch (_) {}
  }
}
btn.sub1.onclick = () => submit(0);
btn.sub2.onclick = () => submit(1);
btn.sub3.onclick = () => submit(2);

btn.finalize.onclick = async () => {
  try {
    btn.finalize.disabled = true;
    const data = encodeFunctionData({ abi: ABI, functionName: "finalizeRun", args: [RUN] });
    await sendTx("finalizeRun", { from: account, to: VEILPAY, data });
    await readRun();
    log("🎉 Run 1 finalized. Klaim: ganti akun MetaMask ke tiap karyawan, refresh halaman, Hubungkan, lalu Klaim gaji. Employer sendiri juga karyawan 3.");
  } catch (err) { log("Gagal finalize: " + (err.message || err) + "\nBerhenti, kirim log ke Hanif."); }
};

btn.claim.onclick = async () => {
  try {
    btn.claim.disabled = true;
    const data = encodeFunctionData({ abi: ABI, functionName: "claimSalary", args: [RUN] });
    await sendTx("claimSalary", { from: account, to: VEILPAY, data });
    await readRun();
    log("🎉 Klaim selesai untuk " + account + ". Ganti akun MetaMask untuk karyawan berikutnya, refresh, Hubungkan, Klaim.");
  } catch (err) { log("Gagal klaim: " + (err.message || err) + "\nBerhenti, kirim log ke Hanif."); }
};
