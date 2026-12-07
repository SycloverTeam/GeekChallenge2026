// SPDX-License-Identifier: GPL-3.0
/*
    Copyright 2021 0KIMS association.

    This file is generated with [snarkJS](https://github.com/iden3/snarkjs).

    snarkJS is a free software: you can redistribute it and/or modify it
    under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    snarkJS is distributed in the hope that it will be useful, but WITHOUT
    ANY WARRANTY; without even the implied warranty of MERCHANTABILITY
    or FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public
    License for more details.

    You should have received a copy of the GNU General Public License
    along with snarkJS. If not, see <https://www.gnu.org/licenses/>.
*/

pragma solidity >=0.7.0 <0.9.0;
// recipe-keccak256: 0xee496a50cabeb25e9d61e34ca88a751709cada7d85844a47825b6d1da5a49f75
// modifiers-keccak256: 0x04aa5fdaa086dc27d1cef5c9e4133061c8bfa47ec223e490135498a7341ca452

contract Groth16Verifier {
    // Scalar field size
    uint256 constant r    = 21888242871839275222246405745257275088548364400416034343698204186575808495617;
    // Base field size
    uint256 constant q   = 21888242871839275222246405745257275088696311157297823662689037894645226208583;

    // Verification Key data
    uint256 constant alphax  = 3514180871956339793915716356844317448615840175749724727693404897312128877034;
    uint256 constant alphay  = 12741988252322711846501966438124523586268605239560467989340862510999136196243;
    uint256 constant betax1  = 10264357955588155796502345449356098981986946386790961986549420918733260574506;
    uint256 constant betax2  = 6242798056953946321294284890423467217233663260008590458028291297841378842744;
    uint256 constant betay1  = 19361885129231988377980650186789298474093246345534876109928892325470802066082;
    uint256 constant betay2  = 21262806555163743010603364095233456106015482103464959434671754201241387094094;
    uint256 constant gammax1 = 11559732032986387107991004021392285783925812861821192530917403151452391805634;
    uint256 constant gammax2 = 10857046999023057135944570762232829481370756359578518086990519993285655852781;
    uint256 constant gammay1 = 4082367875863433681332203403145435568316851327593401208105741076214120093531;
    uint256 constant gammay2 = 8495653923123431417604973247489272438418190587263600148770280649306958101930;
    uint256 constant deltax1 = 11175542249427371926009146990192850422054537910672254734293450311363452999071;
    uint256 constant deltax2 = 4145532734224906538801377163381859616007157854584483215022510605154157996119;
    uint256 constant deltay1 = 1544345563098914576554564323555787392748729476940227180187398326001862226213;
    uint256 constant deltay2 = 10259130170882724839163359237346244633667200039494321928819002064048259600738;

    
    uint256 constant IC0x = 20952537042525523582356109219431660290154085993327768674751254528263689532561;
    uint256 constant IC0y = 4417911099811246821702627542554368018871530705571599556321124734201075901511;
    
    uint256 constant IC1x = 6057393151179336826203859375345180292504228066331097608784290320674947355768;
    uint256 constant IC1y = 1513835648458387017199352422427184860610940260565523673110676008236949432420;
    
    uint256 constant IC2x = 11621283554358343006692795560154740895394271811643575778453805365218765691636;
    uint256 constant IC2y = 12522773221145165921607598431990279146457585498012895021600744390676869862750;
    
    uint256 constant IC3x = 1854177793209717190408652585329923324277614657147290949258118236126561699818;
    uint256 constant IC3y = 14832518071099302344909649531045635953564659645367136003775210620629543449738;
    
    uint256 constant IC4x = 11565945294319134044132115126524898927026314373152787654250739438111142790011;
    uint256 constant IC4y = 18804296516602328404667308987313441963761537991666226269153257682480052137203;
    
    uint256 constant IC5x = 19338783600337395646765939367989187734108847848098471710696338200616627083120;
    uint256 constant IC5y = 20539963913905006758143572950436028877564181397115421753176951545230819484015;
    
    uint256 constant IC6x = 5554417460375566269882979471582143606397742236389343582669783264145249517903;
    uint256 constant IC6y = 20971873375557033592812279633288403472591538635765697062114236830029782291551;
    
    uint256 constant IC7x = 12301478302382025988660998681774143698363334377648124045222033920025694738573;
    uint256 constant IC7y = 13164254964130348120507484865018747324123530954594295779725101048990596711557;
    
    uint256 constant IC8x = 18786569062078834241113701555910529402930137858530731401889896150429792424088;
    uint256 constant IC8y = 1669100508676606513693887798933939059860253620207569208118683601059841363693;
    
 
    // Memory data
    uint16 constant pVk = 0;
    uint16 constant pPairing = 128;

    uint16 constant pLastMem = 896;

    function verifyProof(uint[2] calldata _pA, uint[2][2] calldata _pB, uint[2] calldata _pC, uint[8] calldata _pubSignals) public view returns (bool) {
        assembly {
            function checkField(v) {
                if iszero(lt(v, r)) {
                    mstore(0, 0)
                    return(0, 0x20)
                }
            }
            
            // G1 function to multiply a G1 value(x,y) to value in an address
            function g1_mulAccC(pR, x, y, s) {
                let success
                let mIn := mload(0x40)
                mstore(mIn, x)
                mstore(add(mIn, 32), y)
                mstore(add(mIn, 64), s)

                success := staticcall(sub(gas(), 2000), 7, mIn, 96, mIn, 64)

                if iszero(success) {
                    mstore(0, 0)
                    return(0, 0x20)
                }

                mstore(add(mIn, 64), mload(pR))
                mstore(add(mIn, 96), mload(add(pR, 32)))

                success := staticcall(sub(gas(), 2000), 6, mIn, 128, pR, 64)

                if iszero(success) {
                    mstore(0, 0)
                    return(0, 0x20)
                }
            }

            function checkPairing(pA, pB, pC, pubSignals, pMem) -> isOk {
                let _pPairing := add(pMem, pPairing)
                let _pVk := add(pMem, pVk)

                mstore(_pVk, IC0x)
                mstore(add(_pVk, 32), IC0y)

                // Compute the linear combination vk_x
                
                g1_mulAccC(_pVk, IC1x, IC1y, calldataload(add(pubSignals, 0)))
                
                g1_mulAccC(_pVk, IC2x, IC2y, calldataload(add(pubSignals, 32)))
                
                g1_mulAccC(_pVk, IC3x, IC3y, calldataload(add(pubSignals, 64)))
                
                g1_mulAccC(_pVk, IC4x, IC4y, calldataload(add(pubSignals, 96)))
                
                g1_mulAccC(_pVk, IC5x, IC5y, calldataload(add(pubSignals, 128)))
                
                g1_mulAccC(_pVk, IC6x, IC6y, calldataload(add(pubSignals, 160)))
                
                g1_mulAccC(_pVk, IC7x, IC7y, calldataload(add(pubSignals, 192)))
                
                g1_mulAccC(_pVk, IC8x, IC8y, calldataload(add(pubSignals, 224)))
                

                // -A
                mstore(_pPairing, calldataload(pA))
                mstore(add(_pPairing, 32), mod(sub(q, calldataload(add(pA, 32))), q))

                // B
                mstore(add(_pPairing, 64), calldataload(pB))
                mstore(add(_pPairing, 96), calldataload(add(pB, 32)))
                mstore(add(_pPairing, 128), calldataload(add(pB, 64)))
                mstore(add(_pPairing, 160), calldataload(add(pB, 96)))

                // alpha1
                mstore(add(_pPairing, 192), alphax)
                mstore(add(_pPairing, 224), alphay)

                // beta2
                mstore(add(_pPairing, 256), betax1)
                mstore(add(_pPairing, 288), betax2)
                mstore(add(_pPairing, 320), betay1)
                mstore(add(_pPairing, 352), betay2)

                // vk_x
                mstore(add(_pPairing, 384), mload(add(pMem, pVk)))
                mstore(add(_pPairing, 416), mload(add(pMem, add(pVk, 32))))


                // gamma2
                mstore(add(_pPairing, 448), gammax1)
                mstore(add(_pPairing, 480), gammax2)
                mstore(add(_pPairing, 512), gammay1)
                mstore(add(_pPairing, 544), gammay2)

                // C
                mstore(add(_pPairing, 576), calldataload(pC))
                mstore(add(_pPairing, 608), calldataload(add(pC, 32)))

                // delta2
                mstore(add(_pPairing, 640), deltax1)
                mstore(add(_pPairing, 672), deltax2)
                mstore(add(_pPairing, 704), deltay1)
                mstore(add(_pPairing, 736), deltay2)


                let success := staticcall(sub(gas(), 2000), 8, _pPairing, 768, _pPairing, 0x20)

                isOk := and(success, mload(_pPairing))
            }

            let pMem := mload(0x40)
            mstore(0x40, add(pMem, pLastMem))

            // Validate that all evaluations ∈ F
            
            checkField(calldataload(add(_pubSignals, 0)))
            
            checkField(calldataload(add(_pubSignals, 32)))
            
            checkField(calldataload(add(_pubSignals, 64)))
            
            checkField(calldataload(add(_pubSignals, 96)))
            
            checkField(calldataload(add(_pubSignals, 128)))
            
            checkField(calldataload(add(_pubSignals, 160)))
            
            checkField(calldataload(add(_pubSignals, 192)))
            
            checkField(calldataload(add(_pubSignals, 224)))
            

            // Validate all evaluations
            let isValid := checkPairing(_pA, _pB, _pC, _pubSignals, pMem)

            mstore(0, isValid)
             return(0, 0x20)
         }
     }
 }
