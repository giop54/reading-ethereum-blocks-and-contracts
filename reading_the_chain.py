import random
import json
import os
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware
from web3.providers.rpc import HTTPProvider


# If you use one of the suggested infrastructure providers, the url will be of the form
# now_url  = f"https://eth.nownodes.io/{now_token}"
# alchemy_url = f"https://eth-mainnet.alchemyapi.io/v2/{alchemy_token}"
# infura_url = f"https://mainnet.infura.io/v3/{infura_token}"

def _first_configured_url(environment_variables, default_url):
	for environment_variable in environment_variables:
		url = os.environ.get(environment_variable)
		if url:
			return url
	return default_url


def connect_to_eth():
	url = _first_configured_url(
		(
			"ETH_RPC_URL",
			"ETHEREUM_RPC_URL",
			"MAINNET_RPC_URL",
			"WEB3_PROVIDER_URI",
			"WEB3_ETH_PROVIDER_URI",
		),
		"https://ethereum-rpc.publicnode.com",
	)
	w3 = Web3(HTTPProvider(url))
	return w3


def connect_with_middleware(contract_json):
	url = _first_configured_url(
		(
			"BSC_TESTNET_RPC_URL",
			"BNB_TESTNET_RPC_URL",
			"WEB3_BSC_PROVIDER_URI",
			"WEB3_BNB_PROVIDER_URI",
		),
		"https://data-seed-prebsc-1-s1.bnbchain.org:8545",
	)
	w3 = Web3(HTTPProvider(url))
	w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)

	with open(contract_json) as contract_file:
		contract_data = json.load(contract_file)["bsc"]

	address = Web3.to_checksum_address(contract_data["address"])
	contract = w3.eth.contract(address=address, abi=contract_data["abi"])
	return w3, contract


def is_ordered_block(w3, block_num=None):
	"""
	Takes a block number
	Returns a boolean that tells whether all the transactions in the block are ordered by priority fee

	Before EIP-1559, a block is ordered if and only if all transactions are sorted in decreasing order of the gasPrice field

	After EIP-1559, there are two types of transactions
		*Type 0* The priority fee is tx.gasPrice - block.baseFeePerGas
		*Type 2* The priority fee is min( tx.maxPriorityFeePerGas, tx.maxFeePerGas - block.baseFeePerGas )

	Conveniently, most type 2 transactions set the gasPrice field to be min( tx.maxPriorityFeePerGas + block.baseFeePerGas, tx.maxFeePerGas )
	"""
	if block_num is None:
		block_num = w3
		w3 = connect_to_eth()

	block = w3.eth.get_block(block_num)
	base_fee = block.get("baseFeePerGas")
	previous_priority_fee = None

	for transaction_hash in block["transactions"]:
		transaction = w3.eth.get_transaction(transaction_hash)

		if base_fee is not None and transaction.get("maxPriorityFeePerGas") is not None:
			priority_fee = min(
				transaction["maxPriorityFeePerGas"],
				transaction["maxFeePerGas"] - base_fee,
			)
		elif base_fee is not None:
			priority_fee = transaction["gasPrice"] - base_fee
		else:
			priority_fee = transaction["gasPrice"]

		if previous_priority_fee is not None and priority_fee > previous_priority_fee:
			return False

		previous_priority_fee = priority_fee

	return True


def get_contract_values(contract, admin_address, owner_address):
	"""
	Takes a contract object, and two addresses (as strings) to be used for calling
	the contract to check current on chain values.
	The provided "default_admin_role" is the correctly formatted solidity default
	admin value to use when checking with the contract
	To complete this method you need to make three calls to the contract to get:
	  onchain_root: Get and return the merkleRoot from the provided contract
	  has_role: Verify that the address "admin_address" has the role "default_admin_role" return True/False
	  prime: Call the contract to get and return the prime owned by "owner_address"

	check on available contract functions and transactions on the block explorer at
	https://testnet.bscscan.com/address/0xaA7CAaDA823300D18D3c43f65569a47e78220073
	"""
	default_admin_role = contract.functions.DEFAULT_ADMIN_ROLE().call()

	onchain_root = contract.functions.merkleRoot().call()
	has_role = contract.functions.hasRole(
		default_admin_role,
		Web3.to_checksum_address(admin_address),
	).call()
	prime = contract.functions.getPrimeByOwner(
		Web3.to_checksum_address(owner_address),
	).call()

	return onchain_root, has_role, prime


"""
	This might be useful for testing (main is not run by the grader feel free to change 
	this code anyway that is helpful)
"""
if __name__ == "__main__":
	# These are addresses associated with the Merkle contract (check on contract
	# functions and transactions on the block explorer at
	# https://testnet.bscscan.com/address/0xaA7CAaDA823300D18D3c43f65569a47e78220073
	admin_address = "0xAC55e7d73A792fE1A9e051BDF4A010c33962809A"
	owner_address = "0x793A37a85964D96ACD6368777c7C7050F05b11dE"
	contract_file = "contract_info.json"

	eth_w3 = connect_to_eth()
	cont_w3, contract = connect_with_middleware(contract_file)

	latest_block = eth_w3.eth.get_block_number()
	london_hard_fork_block_num = 12965000
	assert latest_block > london_hard_fork_block_num, f"Error: the chain never got past the London Hard Fork"

	n = 5
	for _ in range(n):
		block_num = random.randint(1, latest_block)
		ordered = is_ordered_block(eth_w3, block_num)
		if ordered:
			print(f"Block {block_num} is ordered")
		else:
			print(f"Block {block_num} is not ordered")
