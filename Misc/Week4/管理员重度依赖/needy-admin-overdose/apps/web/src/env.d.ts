declare global {
  const snarkjs: {
    groth16: {
      fullProve(
        input: { l: string[] },
        wasm: string,
        zkey: string,
      ): Promise<{ proof: unknown; publicSignals: string[] }>;
      exportSolidityCallData(proof: unknown, publicSignals: string[]): Promise<string>;
    };
  };
}

declare module '*.png' {
  const src: string;
  export default src;
}

export {};
